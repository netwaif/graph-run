// graph-run 조립 블록 — 순수 함수. Workflow 스크립트는 import를 못 쓰므로
// 필요한 블록을 스크립트 본문에 복사해 넣는다. 이 파일이 정본이며 tests/test_blocks.mjs가 검증한다.
// 블록 추가 = 여기에 함수 추가 + 테스트 추가.

export function verdictSchema(extra = {}) {
  return {
    type: 'object',
    required: ['pass', 'fail_class', 'notes'],
    properties: {
      pass: { type: 'boolean' },
      fail_class: { type: 'string', description: '실패 원인 분류. pass면 빈 문자열' },
      notes: { type: 'string', description: '근거·지적 사항' },
      ...extra,
    },
  }
}

export function routeByFailClass(verdict, handlers, fallback) {
  if (verdict && verdict.pass) return { routed: 'pass' }
  const h = handlers && handlers[verdict?.fail_class]
  if (h) return h(verdict)
  if (fallback) return fallback(verdict)
  return { routed: 'unhandled', fail_class: verdict?.fail_class }
}

export async function withRetry(fn, { cap = 2, onFail } = {}) {
  let last = null
  for (let attempt = 1; attempt <= cap; attempt++) {
    const v = await fn(attempt, last)
    if (v && v.pass) return { ...v, attempts: attempt }
    last = v
    if (onFail) await onFail(v, attempt)
  }
  return { pass: false, fail_class: 'retry_exhausted', notes: last?.notes ?? '', last, attempts: cap }
}

export function dedupBy(items, keyFn) {
  const seen = new Set(); const out = []
  for (const it of items) { const k = keyFn(it); if (seen.has(k)) continue; seen.add(k); out.push(it) }
  return out
}

// 데이터가 팬아웃 규모를 정한다. predicate가 true인 항목만 에이전트로 보내고
// 나머지는 auto로 통과시킨다.
// mkAgent는 에이전트를 **바로 호출하지 말고 thunk를 반환**해야 한다 — `(it, i) => () => agent(...)`.
// fanoutByData는 mkAgent를 즉시 호출하므로, 값을 반환하면 parallel() 전에 에이전트가 떠서
// "thunk가 던지면 그 슬롯만 null" 계약이 깨진다. thunk를 반환하면 결과를 그대로 넘길 수 있다:
//   const { auto, spawned } = fanoutByData(items, p, (x) => () => agent(`...`, { schema, phase }))
//   const results = await parallel(spawned)
export function fanoutByData(items, predicate, mkAgent) {
  const auto = []; const spawned = []
  items.forEach((it, i) => { if (predicate(it, i)) spawned.push(mkAgent(it, i)); else auto.push(it) })
  return { auto, spawned }
}

export function reportDropped(label, before, after, log) {
  if (before !== after) log(`${label}: ${before}→${after} (${before - after} 누락)`)
}
