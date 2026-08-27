#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C.UTF-8
SRC=/mnt/c/Users/sudol/s1-staging/CODEXCHILD_V031_REVIEW_ERRATA.md
DEST_DIR=/home/sudol/alphavaults/wiki/control-tower
DEST="$DEST_DIR/2026-08-25-codexchild-v031-review-errata.md"
EXPECTED=3dd6e15bc1b3849cbc3bf4e697de9756b4bec46357a94ac9972e0f9b1f5437db
CLI=/home/sudol/.local/bin/alphavaults
src_sha=$(sha256sum "$SRC" | cut -d' ' -f1)
cr_count=$(python3 -c 'from pathlib import Path; print(Path("/mnt/c/Users/sudol/s1-staging/CODEXCHILD_V031_REVIEW_ERRATA.md").read_bytes().count(b"\r"))')
printf 'STAGED_SHA256=%s\nSTAGED_CR_BYTES=%s\n' "$src_sha" "$cr_count"
[ "$src_sha" = "$EXPECTED" ] && [ "$cr_count" = 0 ] || exit 21
mkdir -p "$DEST_DIR"
if [ -e "$DEST" ]; then
  [ "$(sha256sum "$DEST" | cut -d' ' -f1)" = "$EXPECTED" ] || exit 22
else
  tmp="$DEST.tmp.$$"; trap 'rm -f "$tmp"' EXIT
  cp "$SRC" "$tmp"; chmod 0644 "$tmp"
  [ "$(sha256sum "$tmp" | cut -d' ' -f1)" = "$EXPECTED" ] || exit 23
  mv "$tmp" "$DEST"; trap - EXIT
  echo PAGE_CREATED=true
fi
printf 'PAGE_PATH=%s\nPAGE_SHA256=%s\n' "$DEST" "$(sha256sum "$DEST" | cut -d' ' -f1)"
cd /home/sudol/alphavaults
echo '=== INGEST ==='
"$CLI" ingest --incremental "$DEST_DIR"
echo '=== STATUS ==='
"$CLI" status
echo '=== QUERY ==='
"$CLI" query 'GRAPH-RUN-CODEXCHILD-V031-REVIEW-ERRATA-20260825' --mode hybrid --budget 1600
echo SAVE_SEQUENCE_COMPLETE=true
