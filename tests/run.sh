#!/usr/bin/env bash
# graph-run 테스트 러너 — 결정적/오프라인만. 종료코드 0 = 전부 PASS.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fail=0
echo "== python tests =="
for t in "$HERE"/test_*.py; do
  [ -f "$t" ] || continue
  echo "-- $(basename "$t")"; python3 "$t" || fail=1
done
echo "== node tests =="
for t in "$HERE"/test_*.mjs; do
  [ -f "$t" ] || continue
  echo "-- $(basename "$t")"; node "$t" || fail=1
done
echo
if [ "$fail" -eq 0 ]; then echo "ALL TESTS PASS"; else echo "SOME TESTS FAILED"; fi
exit "$fail"
