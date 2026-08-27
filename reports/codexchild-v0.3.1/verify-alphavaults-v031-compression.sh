#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C.UTF-8
PAGE=/home/sudol/alphavaults/wiki/control-tower/2026-08-25-codexchild-v031-compression.md
EXPECTED=6ca2096b438960c3b043997231e3225f336b766fbb47af1af18ff7997ca423fc
CLI=/home/sudol/.local/bin/alphavaults
actual=$(sha256sum "$PAGE" | cut -d' ' -f1)
bytes=$(wc -c < "$PAGE")
printf 'PAGE_SHA256=%s\nPAGE_BYTES=%s\n' "$actual" "$bytes"
[ "$actual" = "$EXPECTED" ] || exit 31
cd /home/sudol/alphavaults
"$CLI" query 'scope exact completion layer' --mode hybrid --budget 1800
