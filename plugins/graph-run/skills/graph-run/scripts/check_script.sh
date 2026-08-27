#!/usr/bin/env bash
# Workflow 스크립트 드라이 체크: 구문 + meta 존재/필수 키 + meta 순수 리터럴 + 금지 호출.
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

# 원본의 사본에서 문자열 리터럴 내용('...'·"..."·`...`)과 주석(//, /* */)을 공백으로 지운다.
# 줄 수·열 위치는 그대로 유지해 줄 번호 보고가 원본과 일치한다.
# 템플릿 리터럴 안의 `${ ... }`는 코드이므로 지우지 않는다(meta 보간 탐지 유지).
stripper="$tmpdir/strip.mjs"
cat > "$stripper" <<'STRIPPER'
import { readFileSync, writeFileSync } from 'node:fs'
const src = readFileSync(process.argv[2], 'utf8')
const out = []
const blank = (c) => (c === '\n' ? '\n' : ' ')
let i = 0
const stack = [] // 템플릿 리터럴 안의 ${} 중첩 추적
let mode = 'code'
let depth = 0
while (i < src.length) {
  const c = src[i]
  const d = src[i + 1]
  if (mode === 'code') {
    if (c === '/' && d === '/') { mode = 'line'; out.push(' ', ' '); i += 2; continue }
    if (c === '/' && d === '*') { mode = 'block'; out.push(' ', ' '); i += 2; continue }
    if (c === "'" || c === '"') { mode = c; out.push(c); i += 1; continue }
    if (c === '`') { stack.push(depth); depth = 0; mode = 'tpl'; out.push(c); i += 1; continue }
    if (c === '{') depth += 1
    if (c === '}') {
      if (depth === 0 && stack.length) { depth = stack.pop(); mode = 'tpl'; out.push(c); i += 1; continue }
      depth -= 1
    }
    out.push(c); i += 1; continue
  }
  if (mode === 'line') {
    if (c === '\n') { mode = 'code'; out.push('\n') } else out.push(' ')
    i += 1; continue
  }
  if (mode === 'block') {
    if (c === '*' && d === '/') { mode = 'code'; out.push(' ', ' '); i += 2; continue }
    out.push(blank(c)); i += 1; continue
  }
  if (mode === "'" || mode === '"') {
    if (c === '\\') { out.push(' ', ' '); i += 2; continue }
    if (c === mode) { mode = 'code'; out.push(c); i += 1; continue }
    out.push(blank(c)); i += 1; continue
  }
  // mode === 'tpl'
  if (c === '\\') { out.push(' ', ' '); i += 2; continue }
  if (c === '$' && d === '{') { stack.push(depth); depth = 0; mode = 'code'; out.push('$', '{'); i += 2; continue }
  if (c === '`') { depth = stack.pop() ?? 0; mode = 'code'; out.push(c); i += 1; continue }
  out.push(blank(c)); i += 1
}
writeFileSync(process.argv[3], out.join(''))
STRIPPER
stripped="$tmpdir/stripped.js"
if ! node "$stripper" "$f" "$stripped" 2>"$errfile"; then
  echo "FAIL: 리터럴 제거 실패"; cat "$errfile"; exit 1
fi

# 실행 시 깨지는 호출 — 문자열·주석 밖에서만 탐지.
hits=$(grep -nE 'Date\.now[[:space:]]*\(|Math\.random[[:space:]]*\(|new[[:space:]]+Date[[:space:]]*\([[:space:]]*\)|(^|[^A-Za-z0-9_$])(require|import)[[:space:]]*\(' "$stripped")
if [ -n "$hits" ]; then
  echo "FAIL: 실행 시 깨지는 호출"
  echo "$hits"
  exit 1
fi

grep -q '^export const meta = {' "$f" || { echo "FAIL: 'export const meta = {' 없음"; exit 1; }
# meta 블록 = 첫 'export const meta' 줄부터 첫 '^};?[[:space:]]*$' 줄까지
# (세미콜론 유무와 무관하게 한 줄로 끝나는 meta도 지원)
# 리터럴을 지운 사본에서 뽑는다 — description: 'run step(1)' 같은 문자열이 오탐되지 않게.
meta=$(awk '
  /^export const meta = \{/ { print; if ($0 ~ /\};?[[:space:]]*$/) exit; p=1; next }
  p { print }
  p && /^\};?[[:space:]]*$/ { exit }
' "$stripped")
if echo "$meta" | grep -Eq '\$\{|[A-Za-z_][A-Za-z0-9_]*\(' ; then
  echo "FAIL: meta는 순수 리터럴이어야 합니다(템플릿 보간·함수 호출 금지)"; exit 1
fi
if ! echo "$meta" | grep -q 'name:' || ! echo "$meta" | grep -q 'description:'; then
  echo "FAIL: meta에 name/description 필요"; exit 1
fi
echo "OK: $f"
