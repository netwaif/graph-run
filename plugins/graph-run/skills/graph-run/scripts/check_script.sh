#!/usr/bin/env bash
# Workflow 스크립트 드라이 체크: 구문 + meta 존재 + meta 순수 리터럴.
set -uo pipefail
f="${1:?usage: check_script.sh <file.js>}"
[ -f "$f" ] || { echo "FAIL: no such file $f"; exit 1; }
tmpdir="$(mktemp -d)"
trap 'rm -rf "$tmpdir"' EXIT
errfile="$tmpdir/err"
# Workflow 스크립트 방언(최상위 await·return)을 async 함수 본문으로 감싸 검사.
# meta 줄의 export만 제거해 함수 안에서도 유효한 지역 선언이 되게 한다.
mjscopy="$tmpdir/check.mjs"
{
  echo "async function __graph_run_check__() {"
  sed 's/^export const meta = /const meta = /' "$f"
  echo "}"
} > "$mjscopy"
if ! node --check "$mjscopy" 2>"$errfile"; then
  echo "FAIL: syntax"; cat "$errfile"; exit 1
fi
grep -q '^export const meta = {' "$f" || { echo "FAIL: 'export const meta = {' 없음"; exit 1; }
# meta 블록 = 첫 'export const meta' 줄부터 첫 '^};?[[:space:]]*$' 줄까지
# (세미콜론 유무와 무관하게 한 줄로 끝나는 meta도 지원)
meta=$(awk '
  /^export const meta = \{/ { print; if ($0 ~ /\};?[[:space:]]*$/) exit; p=1; next }
  p { print }
  p && /^\};?[[:space:]]*$/ { exit }
' "$f")
if echo "$meta" | grep -Eq '\$\{|[A-Za-z_][A-Za-z0-9_]*\(' ; then
  echo "FAIL: meta는 순수 리터럴이어야 합니다(템플릿 보간·함수 호출 금지)"; exit 1
fi
echo "OK: $f"
