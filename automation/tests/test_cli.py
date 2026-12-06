"""CLI integration tests."""

from __future__ import annotations

import json

from nexus_automation.cli import main


def test_cli_audit_emits_json(capsys):
    assert main(["audit"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["platform"]["system"]


def test_cli_analyze_log(tmp_path, capsys):
    log = tmp_path / "app.log"
    log.write_text("2026-01-01T00:00:00Z ERROR boom 42\n", encoding="utf-8")
    assert main(["analyze-log", str(log)]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["levels"]["error"] == 1


def test_cli_healthcheck_failure_returns_nonzero(capsys):
    assert main(["healthcheck", "--url", "http://127.0.0.1:9/none", "--retries", "0"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is False


def test_cli_cleanup_defaults_to_dry_run(tmp_path, capsys):
    target = tmp_path / "x.tmp"
    target.write_text("x", encoding="utf-8")
    assert main(["cleanup", "--root", str(tmp_path), "--pattern", "*.tmp"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["dry_run"] is True
    assert target.exists()
