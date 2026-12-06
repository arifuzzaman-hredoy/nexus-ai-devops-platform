"""Log analyzer tests."""

from __future__ import annotations

from nexus_automation.log_analyzer import analyze_logs, normalize_signature

SAMPLE = """\
2026-12-01T10:00:00Z INFO service started
2026-12-01T10:00:01Z ERROR request 1234 failed with status 500
2026-12-01T10:00:02Z ERROR request 5678 failed with status 500
2026-12-01T10:00:03Z WARN slow query took 1200ms
2026-12-01T10:00:04Z DEBUG cache miss for user 42
"""


def test_level_counts_and_error_rate():
    result = analyze_logs(SAMPLE)
    assert result["lines"] == 5
    assert result["levels"]["error"] == 2
    assert result["levels"]["warning"] == 1
    assert result["error_count"] == 2
    assert result["error_rate"] == 0.4
    assert result["first_error"].startswith("2026-12-01T10:00:01Z ERROR")


def test_similar_errors_are_normalized_into_one_signature():
    result = analyze_logs(SAMPLE)
    assert result["top_signatures"][0]["count"] == 2
    assert "<n>" in result["top_signatures"][0]["signature"]


def test_empty_log_is_safe():
    result = analyze_logs("")
    assert result["lines"] == 0
    assert result["error_rate"] == 0.0
    assert result["top_signatures"] == []


def test_normalize_strips_volatile_values():
    line = "2026-01-01T00:00:00Z ERROR id=0xdeadbeef ip=10.1.2.3 uuid=123e4567-e89b-12d3-a456-426614174000"
    signature = normalize_signature(line)
    for volatile in ("0xdeadbeef", "10.1.2.3", "123e4567"):
        assert volatile not in signature
