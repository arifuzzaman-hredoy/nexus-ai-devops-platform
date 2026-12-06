"""HTTP health checks with bounded retries (stdlib only)."""

from __future__ import annotations

import time
import urllib.error
import urllib.request


def check_endpoint(
    url: str,
    timeout: float = 3.0,
    retries: int = 2,
    backoff: float = 0.2,
) -> dict:
    """Probe a URL and return a structured result; never raises for HTTP errors."""
    if retries < 0:
        raise ValueError("retries must be >= 0")
    attempts = 0
    last_error: str | None = None
    started = time.perf_counter()

    for attempt in range(retries + 1):
        attempts = attempt + 1
        attempt_started = time.perf_counter()
        try:
            with urllib.request.urlopen(url, timeout=timeout) as response:  # noqa: S310
                body = response.read(2048).decode("utf-8", errors="replace")
                status = int(response.status)
                return {
                    "url": url,
                    "ok": 200 <= status < 400,
                    "status": status,
                    "attempts": attempts,
                    "latency_ms": round((time.perf_counter() - attempt_started) * 1000, 2),
                    "total_ms": round((time.perf_counter() - started) * 1000, 2),
                    "body_preview": body[:200],
                    "error": None,
                }
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            last_error = str(exc)
            if attempt < retries:
                time.sleep(backoff * (2**attempt))
        except Exception as exc:  # noqa: BLE001 - a health probe must not crash
            last_error = f"{type(exc).__name__}: {exc}"
            if attempt < retries:
                time.sleep(backoff * (2**attempt))

    return {
        "url": url,
        "ok": False,
        "status": None,
        "attempts": attempts,
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        "total_ms": round((time.perf_counter() - started) * 1000, 2),
        "body_preview": "",
        "error": last_error,
    }
