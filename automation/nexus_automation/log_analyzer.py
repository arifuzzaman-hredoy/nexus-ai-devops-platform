"""Log analysis: level counts, error rate and normalized error signatures."""

from __future__ import annotations

import re
from collections import Counter

LEVEL_RE = re.compile(r"\b(DEBUG|INFO|WARNING|WARN|ERROR|CRITICAL|FATAL)\b", re.IGNORECASE)
_TIMESTAMP_RE = re.compile(
    r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?"
)
_UUID_RE = re.compile(
    r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.IGNORECASE
)
_HEX_RE = re.compile(r"\b0x[0-9a-f]+\b", re.IGNORECASE)
_IP_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b")
_NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?\b")
_SPACE_RE = re.compile(r"\s+")

_LEVEL_ALIASES = {"WARN": "warning", "FATAL": "critical"}


def normalize_signature(line: str, limit: int = 140) -> str:
    """Strip volatile values so similar errors group together."""
    text = _TIMESTAMP_RE.sub("<ts>", line)
    text = _UUID_RE.sub("<uuid>", text)
    text = _HEX_RE.sub("<hex>", text)
    text = _IP_RE.sub("<ip>", text)
    text = _NUMBER_RE.sub("<n>", text)
    text = _SPACE_RE.sub(" ", text).strip()
    return text[:limit]


def analyze_logs(text: str, top_n: int = 5) -> dict:
    """Return counts, error rate and the most frequent error signatures."""
    lines = [line for line in text.splitlines() if line.strip()]
    levels: Counter[str] = Counter()
    signatures: Counter[str] = Counter()
    first_error: str | None = None

    for line in lines:
        match = LEVEL_RE.search(line)
        level = match.group(1).lower() if match else "unknown"
        level = _LEVEL_ALIASES.get(level.upper(), level)
        levels[level] += 1
        if level in {"error", "critical", "warning"}:
            signatures[normalize_signature(line)] += 1
            if first_error is None and level in {"error", "critical"}:
                first_error = line.strip()[:300]

    errors = levels.get("error", 0) + levels.get("critical", 0)
    return {
        "lines": len(lines),
        "levels": dict(sorted(levels.items())),
        "error_count": errors,
        "error_rate": round(errors / len(lines), 4) if lines else 0.0,
        "top_signatures": [
            {"signature": signature, "count": count}
            for signature, count in signatures.most_common(top_n)
        ],
        "first_error": first_error,
    }
