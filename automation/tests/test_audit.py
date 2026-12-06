"""Host audit tests."""

from __future__ import annotations

import json

from nexus_automation.audit import collect_system_info


def test_audit_returns_expected_structure():
    info = collect_system_info()
    assert info["hostname"]
    assert info["platform"]["system"]
    assert info["cpu"]["logical"] >= 1
    assert info["memory"]["total_bytes"] >= 0
    assert isinstance(info["disk"], list) and info["disk"]
    assert 0 <= info["memory"]["used_percent"] <= 100


def test_audit_is_json_serializable():
    payload = json.dumps(collect_system_info())
    assert len(payload) > 50
    assert json.loads(payload)["platform"]["python"]
