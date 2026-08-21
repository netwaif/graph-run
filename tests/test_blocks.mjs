import assert from 'node:assert/strict'
import { verdictSchema, routeByFailClass, withRetry, dedupBy, fanoutByData, reportDropped }
  from '../plugins/graph-run/skills/graph-run/templates/blocks.js'

{ const s = verdictSchema({ score: { type: 'number' } })
  assert.deepEqual(s.required, ['pass', 'fail_class', 'notes'])
  assert.equal(s.properties.score.type, 'number') }

{ assert.deepEqual(routeByFailClass({ pass: true }, {}), { routed: 'pass' })
  const r = routeByFailClass({ pass: false, fail_class: 'style' }, { style: v => 'fix-' + v.fail_class }, () => 'fb')
  assert.equal(r, 'fix-style')
  assert.equal(routeByFailClass({ pass: false, fail_class: 'zzz' }, {}, () => 'fb'), 'fb') }

{ let n = 0
  const ok = await withRetry(async () => (++n === 2 ? { pass: true } : { pass: false, fail_class: 'x', notes: 'no' }), { cap: 3 })
  assert.equal(ok.pass, true); assert.equal(n, 2)
  const bad = await withRetry(async () => ({ pass: false, fail_class: 'x', notes: 'no' }), { cap: 2 })
  assert.equal(bad.fail_class, 'retry_exhausted'); assert.equal(bad.attempts, 2) }

{ assert.deepEqual(dedupBy([{ k: 'a' }, { k: 'b' }, { k: 'a' }], x => x.k).map(x => x.k), ['a', 'b']) }

{ const r = fanoutByData([1, 2, 3, 4], x => x % 2 === 0, (x, i) => `agent(${x}@${i})`)
  assert.deepEqual(r.auto, [1, 3]); assert.deepEqual(r.spawned, ['agent(2@1)', 'agent(4@3)']) }

{ const logs = []; reportDropped('dedup', 5, 3, m => logs.push(m)); reportDropped('same', 2, 2, m => logs.push(m))
  assert.equal(logs.length, 1); assert.match(logs[0], /dedup: 5→3 \(2 누락\)/) }

console.log('blocks ok')
