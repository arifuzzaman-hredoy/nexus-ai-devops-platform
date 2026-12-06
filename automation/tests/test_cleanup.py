"""Cleanup safety tests."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from nexus_automation.cleanup import _ensure_within, cleanup_paths


def test_dry_run_does_not_delete(tmp_path):
    (tmp_path / "a.tmp").write_text("x", encoding="utf-8")
    result = cleanup_paths(tmp_path, patterns=("*.tmp",), dry_run=True)
    assert result["dry_run"] is True
    assert len(result["matched"]) == 1
    assert result["removed"] == []
    assert (tmp_path / "a.tmp").exists()


def test_apply_removes_only_matching_files(tmp_path):
    (tmp_path / "a.tmp").write_text("12345", encoding="utf-8")
    (tmp_path / "keep.log").write_text("keep", encoding="utf-8")
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "b.tmp").write_text("abc", encoding="utf-8")

    result = cleanup_paths(tmp_path, patterns=("*.tmp",), dry_run=False)
    assert len(result["removed"]) == 2
    assert result["bytes_freed"] >= 8
    assert not (tmp_path / "a.tmp").exists()
    assert (tmp_path / "keep.log").exists()


def test_age_filter_skips_recent_files(tmp_path):
    fresh = tmp_path / "fresh.tmp"
    fresh.write_text("x", encoding="utf-8")
    old = tmp_path / "old.tmp"
    old.write_text("x", encoding="utf-8")
    os.utime(old, (time.time() - 10 * 86400, time.time() - 10 * 86400))

    result = cleanup_paths(tmp_path, patterns=("*.tmp",), older_than_days=5, dry_run=False)
    assert [Path(p).name for p in result["removed"]] == ["old.tmp"]
    assert fresh.exists()


def test_paths_outside_root_are_refused(tmp_path):
    with pytest.raises(ValueError):
        _ensure_within(tmp_path, tmp_path.parent / "outside.txt")


def test_missing_root_raises(tmp_path):
    with pytest.raises(NotADirectoryError):
        cleanup_paths(tmp_path / "missing", patterns=("*.tmp",))
