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
echo "== Codex-native runner contract =="
if [ ! -x "$HERE/../plugins/graph-run/skills/graph-run/scripts/codex_runner.mjs" ]; then
  echo "FAIL: codex_runner.mjs missing or not executable"
  fail=1
fi
node_major="$(node -p 'process.versions.node.split(".")[0]')"
if [ "$node_major" -lt 22 ]; then
  echo "FAIL: Codex-native runner requires Node 22+ (found $node_major)"
  fail=1
fi
echo "== node tests =="
for t in "$HERE"/test_*.mjs; do
  [ -f "$t" ] || continue
  echo "-- $(basename "$t")"; node "$t" || fail=1
done
echo
if [ "$fail" -eq 0 ]; then echo "ALL TESTS PASS"; else echo "SOME TESTS FAILED"; fi
exit "$fail"
