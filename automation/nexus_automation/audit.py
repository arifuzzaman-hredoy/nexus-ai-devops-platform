"""Host audit: OS, CPU, memory and disk facts without third-party dependencies."""

from __future__ import annotations

import ctypes
import getpass
import os
import platform
import shutil
import socket
import sys
from datetime import UTC, datetime
from pathlib import Path


class _MemoryStatusEx(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def _memory_bytes() -> tuple[int, int]:
    """Return (total_bytes, used_bytes); (0, 0) when unsupported."""
    if sys.platform.startswith("linux"):
        try:
            info: dict[str, int] = {}
            for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
                key, _, rest = line.partition(":")
                info[key.strip()] = int(rest.strip().split()[0]) * 1024
            total = info.get("MemTotal", 0)
            available = info.get("MemAvailable", info.get("MemFree", 0))
            return total, max(total - available, 0)
        except (OSError, ValueError):
            return 0, 0
    if sys.platform == "win32":
        try:
            status = _MemoryStatusEx()
            status.dwLength = ctypes.sizeof(_MemoryStatusEx)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                total = int(status.ullTotalPhys)
                return total, total - int(status.ullAvailPhys)
        except (AttributeError, OSError):
            return 0, 0
    return 0, 0


def _disk_facts(path: Path) -> dict:
    try:
        usage = shutil.disk_usage(path)
    except OSError as exc:
        return {"path": str(path), "error": str(exc)}
    used_percent = round((usage.used / usage.total) * 100, 1) if usage.total else 0.0
    return {
        "path": str(path),
        "total_bytes": usage.total,
        "used_bytes": usage.used,
        "free_bytes": usage.free,
        "used_percent": used_percent,
    }


def collect_system_info() -> dict:
    """Collect a JSON-serializable snapshot of the host."""
    total_memory, used_memory = _memory_bytes()
    anchors: list[Path] = []
    for candidate in (Path.cwd(), Path.home()):
        if candidate.exists() and candidate.anchor not in {str(a) for a in anchors}:
            anchors.append(candidate)
    if Path.cwd().anchor:
        anchor = Path(Path.cwd().anchor)
        if str(anchor) not in {str(a) for a in anchors}:
            anchors.insert(0, anchor)

    load_average: list[float] | None = None
    if hasattr(os, "getloadavg"):
        try:
            load_average = [round(value, 2) for value in os.getloadavg()]
        except OSError:
            load_average = None

    return {
        "collected_at": datetime.now(UTC).isoformat(),
        "hostname": socket.gethostname(),
        "user": getpass.getuser(),
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "python": platform.python_version(),
            "executable": sys.executable,
        },
        "cpu": {"logical": os.cpu_count() or 0, "load_average": load_average},
        "memory": {
            "total_bytes": total_memory,
            "used_bytes": used_memory,
            "used_percent": round((used_memory / total_memory) * 100, 1) if total_memory else 0.0,
        },
        "disk": [_disk_facts(path) for path in anchors],
    }
