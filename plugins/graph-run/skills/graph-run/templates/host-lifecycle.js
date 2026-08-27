export const meta = { name: 'graph-run-host', description: 'FIT and DESIGN then stop at the owner gate', phases: ['FIT', 'DESIGN', 'OWNER_GATE'] }

// 호스트 런은 FIT과 DESIGN만 한다. 승인은 바깥의 approval.json + compile_workflow.py가
// 기계 조건으로 소비하고, 도메인 그래프는 런 2(codex_runner.mjs --require-lifecycle)가 돈다.

const VERIFY = { type: 'object', additionalProperties: false, properties: { pass: { type: 'boolean' }, notes: { type: 'string' } }, required: ['pass', 'notes'] }

async function produceAndVerify(baseName, phase, producerRole, producerSchema, producerTask, verifierTask) {
  const labels = ['', ' retry1']
  let produced
  let verified
  for (let i = 0; i < labels.length; i += 1) {
    const suffix = labels[i]
    const name = suffix ? `${baseName}_retry1` : baseName
    // 재시도는 "미달 지적"을 실어 보낸다 — 지적 없는 재시도는 같은 실패를 반복한다.
    const critique = suffix && verified && typeof verified.notes === 'string' && verified.notes
      ? `\n\n[검수 반려 지적 — 아래를 고쳐 다시 제출]\n${verified.notes}`
      : ''
    produced = await agent(String(args.task) + critique, {
      name,
      task: suffix ? `${producerTask} retry` : producerTask,
      role: producerRole,
      phase,
      schema: producerSchema,
    })
    verified = await agent(String(args.task), {
      name: suffix ? `${baseName}_verifier_retry1` : `${baseName}_verifier`,
      task: suffix ? `${verifierTask} retry` : verifierTask,
      role: 'EVALUATOR',
      phase,
      schema: VERIFY,
    })
    if (verified.pass === true) return { produced, verified }
  }
  return { produced, verified, failed: true }
}

const fitLoop = await produceAndVerify('fit', 'FIT', 'ARCHITECT', {
  type: 'object', additionalProperties: false,
  properties: {
    verdict: { type: 'string', enum: ['session', 'loop', 'subagent', 'graph'] },
    recommendation: { type: 'string' },
    axes: {
      type: 'array',
      items: {
        type: 'object', additionalProperties: false,
        properties: {
          name: { type: 'string' },
          question: { type: 'string' },
          signal: { type: 'string' },
          leans: { type: 'string' },
        },
        required: ['name', 'question', 'signal', 'leans'],
      },
    },
  },
  required: ['verdict', 'recommendation', 'axes'],
}, 'Fit check', 'Fit verify')
const fit = fitLoop.produced
const fitVerifier = fitLoop.verified
if (!Array.isArray(fit.axes) || fit.axes.length !== 5) {
  return { stop: 'fit-axes-missing', fit, fit_verifier: fitVerifier }
}
if (fit.verdict !== 'graph' || fitVerifier.pass !== true) {
  return { stop: 'not-graph', fit, fit_verifier: fitVerifier }
}

const designLoop = await produceAndVerify('design', 'DESIGN', 'ARCHITECT', {
  type: 'object', additionalProperties: false,
  properties: {
    nodes: {
      type: 'array',
      items: {
        type: 'object', additionalProperties: false,
        properties: {
          name: { type: 'string' },
          input: { type: 'string' },
          schema: { type: 'string' },
          model: { type: 'string' },
          isolation: { type: 'string' },
          count_source: { type: 'string' },
        },
        required: ['name', 'input', 'schema', 'model', 'isolation', 'count_source'],
      },
    },
    edges: {
      type: 'array',
      items: {
        type: 'object', additionalProperties: false,
        properties: {
          fail_class: { type: 'string' },
          route: { type: 'string' },
        },
        required: ['fail_class', 'route'],
      },
    },
  },
  required: ['nodes', 'edges'],
}, 'Graph design', 'Design verify')
const design = designLoop.produced
const designVerifier = designLoop.verified
if (designVerifier.pass !== true) {
  return { stop: 'design-rejected', fit, fit_verifier: fitVerifier, design, design_verifier: designVerifier }
}

// 승인 여부와 무관하게 호스트는 여기서 끝난다. 다음 단계는 approval.json → compile → 런 2.
return { waiting: 'OWNER_GATE', fit, fit_verifier: fitVerifier, design, design_verifier: designVerifier }
