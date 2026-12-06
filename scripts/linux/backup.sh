#!/usr/bin/env bash
# Checksummed tar backup with retention. Usage:
#   scripts/linux/backup.sh <source_dir> <backup_dir> [keep]
set -euo pipefail

SOURCE="${1:?usage: backup.sh <source_dir> <backup_dir> [keep]}"
DEST="${2:?usage: backup.sh <source_dir> <backup_dir> [keep]}"
KEEP="${3:-7}"

[[ -d "$SOURCE" ]] || { echo "source not found: $SOURCE" >&2; exit 1; }
mkdir -p "$DEST"

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
ARCHIVE="$DEST/nexus-${STAMP}.tar.gz"

tar -czf "$ARCHIVE" -C "$(dirname "$SOURCE")" "$(basename "$SOURCE")"
sha256sum "$ARCHIVE" > "${ARCHIVE}.sha256"

echo "created $ARCHIVE"
cat "${ARCHIVE}.sha256"

# Keep only the newest N archives (plus their checksums).
mapfile -t OLD < <(ls -1t "$DEST"/nexus-*.tar.gz 2>/dev/null | tail -n +"$((KEEP + 1))")
for file in "${OLD[@]:-}"; do
  [[ -n "$file" ]] || continue
  rm -f "$file" "${file}.sha256"
  echo "pruned $file"
done
