#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C.UTF-8
SRC=/mnt/c/Users/sudol/s1-staging/CODEXCHILD_V030_COMPRESSION_PACKET.md
DEST_DIR=/home/sudol/alphavaults/wiki/control-tower
DEST="$DEST_DIR/2026-08-25-codexchild-v030-compression.md"
EXPECTED=094539f51571b1542a5faec9d1c550e6eccda3202c9b56e7d066fa65c06d1bfb
CLI=/home/sudol/.local/bin/alphavaults

src_sha=$(sha256sum "$SRC" | cut -d' ' -f1)
cr_count=$(python3 -c 'from pathlib import Path; print(Path("/mnt/c/Users/sudol/s1-staging/CODEXCHILD_V030_COMPRESSION_PACKET.md").read_bytes().count(b"\r"))')
printf 'STAGED_SHA256=%s\n' "$src_sha"
printf 'STAGED_CR_BYTES=%s\n' "$cr_count"
[ "$src_sha" = "$EXPECTED" ] || { echo STAGED_SHA_MISMATCH; exit 21; }
[ "$cr_count" = "0" ] || { echo STAGED_CRLF_UNEXPECTED; exit 22; }
mkdir -p "$DEST_DIR"
if [ -e "$DEST" ]; then
  existing_sha=$(sha256sum "$DEST" | cut -d' ' -f1)
  printf 'PAGE_PREEXISTING_SHA256=%s\n' "$existing_sha"
  [ "$existing_sha" = "$EXPECTED" ] || { echo PAGE_EXISTS_WITH_DIFFERENT_BYTES; exit 23; }
else
  tmp="$DEST.tmp.$$"
  trap 'rm -f "$tmp"' EXIT
  cp "$SRC" "$tmp"
  chmod 0644 "$tmp"
  tmp_sha=$(sha256sum "$tmp" | cut -d' ' -f1)
  [ "$tmp_sha" = "$EXPECTED" ] || { echo TEMP_SHA_MISMATCH; exit 24; }
  mv "$tmp" "$DEST"
  trap - EXIT
  echo PAGE_CREATED=true
fi
page_sha=$(sha256sum "$DEST" | cut -d' ' -f1)
printf 'PAGE_PATH=%s\n' "$DEST"
printf 'PAGE_SHA256=%s\n' "$page_sha"
[ "$page_sha" = "$EXPECTED" ] || { echo PAGE_SHA_MISMATCH; exit 25; }

cd /home/sudol/alphavaults
echo '=== INGEST ==='
"$CLI" ingest --incremental "$DEST_DIR"
echo '=== STATUS ==='
"$CLI" status
echo '=== QUERY ==='
"$CLI" query 'GRAPH-RUN-CODEXCHILD-V030-COMPRESSION-20260825' --mode hybrid --budget 2500
echo '=== LINT ==='
set +e
"$CLI" lint "$DEST_DIR"
lint_rc=$?
set -e
printf 'LINT_RC=%s\n' "$lint_rc"
echo SAVE_SEQUENCE_COMPLETE=true
