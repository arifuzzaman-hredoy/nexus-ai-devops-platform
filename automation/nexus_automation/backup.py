"""Safe, checksummed backups with retention pruning."""

from __future__ import annotations

import hashlib
import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path


def _sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(chunk_size), b""):
            digest.update(block)
    return digest.hexdigest()


def create_backup(
    sources: list[str | Path],
    dest_dir: str | Path,
    label: str = "nexus",
) -> dict:
    """Create a zip archive plus a JSON manifest containing SHA-256 hashes."""
    if not sources:
        raise ValueError("at least one source path is required")
    destination = Path(dest_dir)
    destination.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    archive_path = destination / f"{label}-{timestamp}.zip"
    manifest_entries: list[dict] = []

    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for source in sources:
            path = Path(source)
            if not path.exists():
                raise FileNotFoundError(f"backup source does not exist: {path}")
            files = [path] if path.is_file() else sorted(p for p in path.rglob("*") if p.is_file())
            for file_path in files:
                if file_path.is_symlink():
                    continue
                arcname = (
                    file_path.name
                    if path.is_file()
                    else (Path(path.name) / file_path.relative_to(path)).as_posix()
                )
                archive.write(file_path, arcname=arcname)
                manifest_entries.append(
                    {
                        "arcname": arcname,
                        "size_bytes": file_path.stat().st_size,
                        "sha256": _sha256_file(file_path),
                    }
                )

    manifest = {
        "label": label,
        "created_at": datetime.now(UTC).isoformat(),
        "archive": archive_path.name,
        "archive_sha256": _sha256_file(archive_path),
        "file_count": len(manifest_entries),
        "total_bytes": sum(entry["size_bytes"] for entry in manifest_entries),
        "files": manifest_entries,
    }
    manifest_path = archive_path.with_suffix(".manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return {
        "archive": str(archive_path),
        "manifest": str(manifest_path),
        "sha256": manifest["archive_sha256"],
        "files": manifest["file_count"],
        "bytes": archive_path.stat().st_size,
    }


def prune_backups(dest_dir: str | Path, keep: int = 7, label: str = "nexus") -> list[str]:
    """Delete oldest archives (and manifests) beyond ``keep``. Returns removed paths."""
    if keep < 1:
        raise ValueError("keep must be >= 1")
    destination = Path(dest_dir)
    if not destination.is_dir():
        return []
    archives = sorted(
        (p for p in destination.glob(f"{label}-*.zip") if p.is_file()),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    removed: list[str] = []
    for archive in archives[keep:]:
        manifest = archive.with_suffix(".manifest.json")
        archive.unlink(missing_ok=True)
        if manifest.exists():
            manifest.unlink()
        removed.append(str(archive))
    return removed
