"""Backup and retention tests."""

from __future__ import annotations

import hashlib
import json
import os
import zipfile
from pathlib import Path

from nexus_automation.backup import create_backup, prune_backups


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_backup_archive_and_manifest(tmp_path):
    source = tmp_path / "data"
    source.mkdir()
    (source / "a.txt").write_text("alpha", encoding="utf-8")
    nested = source / "nested"
    nested.mkdir()
    (nested / "b.txt").write_text("beta", encoding="utf-8")

    result = create_backup([source], tmp_path / "backups", label="unit")

    archive = Path(result["archive"])
    manifest_path = Path(result["manifest"])
    assert archive.is_file() and archive.suffix == ".zip"
    assert manifest_path.is_file()
    assert result["files"] == 2
    assert result["sha256"] == _sha256(archive)

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["file_count"] == 2
    assert {entry["arcname"] for entry in manifest["files"]} == {"data/a.txt", "data/nested/b.txt"}

    with zipfile.ZipFile(archive) as bundle:
        assert bundle.read("data/a.txt") == b"alpha"


def test_backup_missing_source_raises(tmp_path):
    try:
        create_backup([tmp_path / "missing"], tmp_path / "backups")
    except FileNotFoundError as exc:
        assert "missing" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected FileNotFoundError")


def test_prune_keeps_newest_archives(tmp_path):
    destination = tmp_path / "backups"
    destination.mkdir()
    archives = []
    for index in range(4):
        archive = destination / f"unit-2026010{index + 1}T000000Z.zip"
        archive.write_bytes(b"zip")
        manifest = archive.with_suffix(".manifest.json")
        manifest.write_text("{}", encoding="utf-8")
        os.utime(archive, (1_700_000_000 + index, 1_700_000_000 + index))
        archives.append(archive)

    removed = prune_backups(destination, keep=2, label="unit")

    assert len(removed) == 2
    remaining = list(destination.glob("unit-*.zip"))
    assert len(remaining) == 2
    assert archives[-1].exists() and archives[-2].exists()


def test_prune_rejects_invalid_keep(tmp_path):
    try:
        prune_backups(tmp_path, keep=0)
    except ValueError:
        pass
    else:  # pragma: no cover
        raise AssertionError("expected ValueError")
