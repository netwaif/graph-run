// graph-run 워크플로우 템플릿 — 도메인 내용 없음. 설계 제시·승인 후 본문을 채운다.
// 규칙: meta는 순수 리터럴 / Date.now()·Math.random()·new Date() 금지 / `import`/`require` 금지(블록은 아래 복사본 사용)
export const meta = {
  name: '__TASK__',
  description: '__TASK__ 그래프 실행',
  phases: [],
}

// ── 블록(정본: templates/blocks.js — 수정 시 정본·테스트 먼저) ─────────────
function verdictSchema(extra = {}) {
  return { type: 'object', required: ['pass', 'fail_class', 'notes'],
    properties: { pass: { type: 'boolean' }, fail_class: { type: 'string', description: '실패 원인 분류. pass면 빈 문자열' }, notes: { type: 'string', description: '근거·지적 사항' }, ...extra } }
}
function routeByFailClass(verdict, handlers, fallback) {
  if (verdict && verdict.pass) return { routed: 'pass' }
  const h = handlers && handlers[verdict?.fail_class]
  if (h) return h(verdict)
  if (fallback) return fallback(verdict)
  return { routed: 'unhandled', fail_class: verdict?.fail_class }
}
async function withRetry(fn, { cap = 2, onFail } = {}) {
  let last = null
  for (let attempt = 1; attempt <= cap; attempt++) {
    const v = await fn(attempt, last)
    if (v && v.pass) return { ...v, attempts: attempt }
    last = v
    if (onFail) await onFail(v, attempt)
  }
  return { pass: false, fail_class: 'retry_exhausted', notes: last?.notes ?? '', last, attempts: cap }
}
function dedupBy(items, keyFn) {
  const seen = new Set(); const out = []
  for (const it of items) { const k = keyFn(it); if (seen.has(k)) continue; seen.add(k); out.push(it) }
  return out
}
function fanoutByData(items, predicate, mkAgent) {
  const auto = []; const spawned = []
  items.forEach((it, i) => { if (predicate(it, i)) spawned.push(mkAgent(it, i)); else auto.push(it) })
  return { auto, spawned }
}
function reportDropped(label, before, after, log) {
  if (before !== after) log(`${label}: ${before}→${after} (${before - after} 누락)`)
}

// ── 본문 ──────────────────────────────────────────────────────────────────
// 입력: args (예: { items: [...], day: 3 }) — 팬아웃 규모는 args/데이터가 정한다.
// 사용 예시(주석):
//   phase('Make')
//   const VERDICT = verdictSchema({ section: { type: 'string' } })
//   const items = dedupBy(args.items, x => x.key); reportDropped('dedup', args.items.length, items.length, log)
//   // mkAgent는 thunk를 반환한다 — parallel()이 부를 때 에이전트가 뜬다(던지면 그 슬롯만 null)
//   const { auto, spawned } = fanoutByData(items, x => x.needsJudgment, (x) => () => agent(`...${x.text}`, { schema: VERDICT, phase: 'Make' }))
//   const results = await parallel(spawned)
//   for (const v of results.filter(Boolean)) routeByFailClass(v, { style: () => log('style fix'), facts: () => log('facts fix') }, v => log('unhandled ' + v.fail_class))
const results = []
return { results, note: '본문을 설계대로 채우세요' }
