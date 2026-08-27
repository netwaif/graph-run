#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C.UTF-8
SRC=/mnt/c/Users/sudol/s1-staging/CODEXCHILD_V031_COMPRESSION_PACKET.md
DEST_DIR=/home/sudol/alphavaults/wiki/control-tower
DEST="$DEST_DIR/2026-08-25-codexchild-v031-compression.md"
EXPECTED=6ca2096b438960c3b043997231e3225f336b766fbb47af1af18ff7997ca423fc
CLI=/home/sudol/.local/bin/alphavaults

src_sha=$(sha256sum "$SRC" | cut -d' ' -f1)
cr_count=$(python3 -c 'from pathlib import Path; print(Path("/mnt/c/Users/sudol/s1-staging/CODEXCHILD_V031_COMPRESSION_PACKET.md").read_bytes().count(b"\r"))')
printf 'STAGED_SHA256=%s\nSTAGED_CR_BYTES=%s\n' "$src_sha" "$cr_count"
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
  [ "$(sha256sum "$tmp" | cut -d' ' -f1)" = "$EXPECTED" ] || { echo TEMP_SHA_MISMATCH; exit 24; }
  mv "$tmp" "$DEST"
  trap - EXIT
  echo PAGE_CREATED=true
fi
page_sha=$(sha256sum "$DEST" | cut -d' ' -f1)
printf 'PAGE_PATH=%s\nPAGE_SHA256=%s\n' "$DEST" "$page_sha"
[ "$page_sha" = "$EXPECTED" ] || { echo PAGE_SHA_MISMATCH; exit 25; }

cd /home/sudol/alphavaults
echo '=== INGEST ==='
"$CLI" ingest --incremental "$DEST_DIR"
echo '=== STATUS ==='
"$CLI" status
echo '=== QUERY ==='
"$CLI" query 'GRAPH-RUN-CODEXCHILD-V031-COMPRESSION-20260825' --mode hybrid --budget 2500
echo '=== LINT ==='
set +e
"$CLI" lint "$DEST_DIR"
lint_rc=$?
set -e
printf 'LINT_RC=%s\n' "$lint_rc"
echo SAVE_SEQUENCE_COMPLETE=true
