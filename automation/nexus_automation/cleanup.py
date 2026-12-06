"""Guarded cleanup of temporary files.

Safety rules: paths must resolve inside the declared root, symlinks are skipped,
and the default mode is a dry run.
"""

from __future__ import annotations

import time
from pathlib import Path


def _ensure_within(root: Path, candidate: Path) -> None:
    resolved_root = root.resolve()
    resolved = candidate.resolve()
    if resolved != resolved_root and resolved_root not in resolved.parents:
        raise ValueError(f"refusing to touch path outside root: {candidate}")


def cleanup_paths(
    root: str | Path,
    patterns: tuple[str, ...] = ("*.tmp", "*.log"),
    older_than_days: float | None = None,
    dry_run: bool = True,
) -> dict:
    """Find and optionally delete files matching glob patterns under ``root``."""
    root_path = Path(root)
    if not root_path.is_dir():
        raise NotADirectoryError(f"root is not a directory: {root_path}")

    matched: list[str] = []
    removed: list[str] = []
    skipped: list[dict] = []
    bytes_freed = 0
    cutoff = time.time() - older_than_days * 86400 if older_than_days is not None else None

    for pattern in patterns:
        for candidate in root_path.rglob(pattern):
            if not candidate.is_file():
                continue
            try:
                _ensure_within(root_path, candidate)
            except ValueError as exc:
                skipped.append({"path": str(candidate), "reason": str(exc)})
                continue
            if candidate.is_symlink():
                skipped.append({"path": str(candidate), "reason": "symlink"})
                continue
            if cutoff is not None and candidate.stat().st_mtime > cutoff:
                skipped.append({"path": str(candidate), "reason": "too recent"})
                continue
            matched.append(str(candidate))
            if dry_run:
                continue
            size = candidate.stat().st_size
            candidate.unlink()
            removed.append(str(candidate))
            bytes_freed += size

    return {
        "root": str(root_path),
        "dry_run": dry_run,
        "patterns": list(patterns),
        "matched": matched,
        "removed": removed,
        "skipped": skipped,
        "bytes_freed": bytes_freed,
    }
