#!/usr/bin/env node
/**
 * Dependency-free Codex host for graph-run's Workflow JavaScript dialect.
 *
 * The workflow is dry-checked before evaluation, then executed inside a vm
 * context that exposes only args and the five graph-run runtime primitives.
 * Codex prompts are always passed as child-process arguments, never to a shell.
 */
import { spawn, spawnSync } from 'node:child_process'
import { createHash, randomUUID } from 'node:crypto'
import {
  appendFileSync,
  existsSync,
  mkdtempSync,
  mkdirSync,
  readFileSync,
  readdirSync,
  realpathSync,
  renameSync,
  rmSync,
  statSync,
  unlinkSync,
  writeFileSync,
} from 'node:fs'
import { homedir, tmpdir } from 'node:os'
import path from 'node:path'
import process from 'node:process'
import vm from 'node:vm'
import { fileURLToPath } from 'node:url'

const RUNNER_FILE = fileURLToPath(import.meta.url)
const RUNNER_VERSION = '0.3.1'
const HERE = path.dirname(RUNNER_FILE)
const CHECK_SCRIPT = path.join(HERE, 'check_script.sh')
const SANDBOXES = new Set(['read-only', 'workspace-write', 'danger-full-access'])
const EFFORTS = new Set(['none', 'low', 'medium', 'high', 'max', 'ultra', 'xhigh'])
const MODEL_PLAN_SCHEMA = 'codexchild.model-plan.v1'
const MODEL_PLAN_COMPILER = 'graph-run-codex-model-plan'
const MODEL_PLAN_ROUTER = 'cross-vendor-model-effort-router'
const SHA256_PATTERN = /^[0-9a-f]{64}$/
const LIFECYCLE_NODE_IDS = ['FIT', 'DESIGN', 'OWNER_GATE', 'SCAFFOLD']
const LIFECYCLE_STATUSES = new Set(['pending', 'running', 'PASS', 'FAIL', 'WAITING_OWNER'])

class RunnerError extends Error {
  constructor(code, message, details = undefined) {
    super(message)
    this.name = 'RunnerError'
    this.code = code
    this.details = details
  }
}

function usage() {
  return [
    'Usage: codex_runner.mjs --script <file> [--cwd <dir>] [--args <json> | --args-file <file>]',
    '  --state-dir <dir> --sandbox <read-only|workspace-write|danger-full-access>',
    '  [--resume-from <runId|runDir>] [--model-plan <file>]',
    '  [--lifecycle-state <file>] [--require-lifecycle]',
    '  [--codex-home <dir>] [--codex-bin <path>] [--grok-bin <path>] [--claude-bin <path>] [--gemini-bin <path>]',
  ].join('\n')
}

function parseCli(argv) {
  const options = {}
  const valueFlags = new Set([
    '--script', '--cwd', '--args', '--args-file', '--state-dir', '--sandbox',
    '--resume-from', '--model-plan', '--codex-home', '--codex-bin', '--grok-bin',
    '--claude-bin', '--gemini-bin',
    '--lifecycle-state',
  ])
  for (let index = 0; index < argv.length; index += 1) {
    const flag = argv[index]
    if (flag === '--help' || flag === '-h') return { help: true }
    if (flag === '--require-lifecycle') {
      if (Object.hasOwn(options, 'require_lifecycle')) throw new RunnerError('CLI_USAGE', `Duplicate option: ${flag}`)
      options.require_lifecycle = true
      continue
    }
    if (!valueFlags.has(flag)) throw new RunnerError('CLI_USAGE', `Unknown option: ${flag}`)
    if (index + 1 >= argv.length) throw new RunnerError('CLI_USAGE', `Missing value for ${flag}`)
    const key = flag.slice(2).replaceAll('-', '_')
    if (Object.hasOwn(options, key)) throw new RunnerError('CLI_USAGE', `Duplicate option: ${flag}`)
    options[key] = argv[index + 1]
    index += 1
  }
  if (!options.script) throw new RunnerError('CLI_USAGE', '--script is required')
  if (!options.state_dir) throw new RunnerError('CLI_USAGE', '--state-dir is required')
  if (options.args !== undefined && options.args_file !== undefined) {
    throw new RunnerError('CLI_USAGE', '--args and --args-file are mutually exclusive')
  }
  options.cwd ??= process.cwd()
  options.sandbox ??= 'workspace-write'
  options.codex_home ??= process.env.CODEX_HOME || path.join(homedir(), '.codex')
  options.codex_bin ??= process.env.GRAPH_RUN_CODEX_BIN || 'codex'
  options.grok_bin ??= process.env.GRAPH_RUN_GROK_BIN || 'grok'
  options.claude_bin ??= process.env.GRAPH_RUN_CLAUDE_BIN || 'claude'
  options.gemini_bin ??= process.env.GRAPH_RUN_GEMINI_BIN || 'gemini'
  if (!SANDBOXES.has(options.sandbox)) {
    throw new RunnerError('CLI_USAGE', `Unsupported sandbox: ${options.sandbox}`)
  }
  return options
}

function stableJson(value) {
  if (value === null || typeof value !== 'object') return JSON.stringify(value)
  if (Array.isArray(value)) return `[${value.map(stableJson).join(',')}]`
  const keys = Object.keys(value).sort()
  return `{${keys.map(key => `${JSON.stringify(key)}:${stableJson(value[key])}`).join(',')}}`
}

function hashText(value) {
  return createHash('sha256').update(value).digest('hex')
}

function resolveBinary(requested) {
  if (!requested) return requested
  const candidate = requested.includes(path.sep) ? path.resolve(requested) : requested
  return candidate.includes(path.sep) && existsSync(candidate) ? realpathSync(candidate) : candidate
}

function providerEffort(backend, effort) {
  if (!effort) return effort
  if ((backend === 'grok' || backend === 'codex' || backend === 'claude') && (effort === 'max' || effort === 'ultra')) return 'xhigh'
  return effort
}

function childBackendForModel(model) {
  const value = typeof model === 'string' ? model.trim().toLowerCase() : ''
  if (!value) return 'codex'
  if (/^grok(?:[-:]|$)/.test(value)) return 'grok'
  if (/^gemini(?:[-:]|$)/.test(value)) return 'gemini'
  if (/^(claude|opus|sonnet|haiku|fable|mythos)(?:[-:]|$)/.test(value)) return 'claude'
  return 'codex'
}

function extractJsonObjectFromText(text) {
  const source = String(text || '')
  let found
  // Markdown-fenced blocks first: real Claude/Gemini children wrap JSON in ```json fences.
  const fence = /```[A-Za-z0-9_-]*[ \t]*\r?\n?([\s\S]*?)```/g
  let match
  while ((match = fence.exec(source)) !== null) {
    try {
      const value = JSON.parse(match[1].trim())
      if (value && typeof value === 'object' && !Array.isArray(value)) found = value
    } catch {
      // keep scanning for a later parseable fenced block
    }
  }
  if (found) return found
  for (let index = 0; index < source.length; index += 1) {
    if (source[index] !== '{') continue
    try {
      const value = JSON.parse(source.slice(index))
      if (value && typeof value === 'object' && !Array.isArray(value)) found = value
    } catch {
      // keep scanning for a later complete object
    }
  }
  if (found) return found
  // Last resort: an object with trailing prose after it ("{...} Done.").
  const first = source.indexOf('{')
  const last = source.lastIndexOf('}')
  if (first >= 0 && last > first) {
    try {
      const value = JSON.parse(source.slice(first, last + 1))
      if (value && typeof value === 'object' && !Array.isArray(value)) return value
    } catch {
      // fall through — caller stays fail-closed
    }
  }
  return found
}

function extractGrokStructuredValue(stdout) {
  const text = String(stdout || '').trim()
  if (!text) throw new Error('empty grok stdout')
  const unwrap = value => {
    if (value && typeof value === 'object' && value.stopReason && value.stopReason !== 'end_turn') {
      throw new Error(`grok stopped: ${value.stopReason}`)
    }
    if (value && typeof value === 'object' && value.structuredOutput != null) {
      return value.structuredOutput
    }
    if (value && typeof value === 'object' && typeof value.text === 'string') {
      const embedded = extractJsonObjectFromText(value.text)
      if (embedded) return embedded
    }
    if (value && typeof value === 'object' && Object.hasOwn(value, 'structuredOutput')) {
      throw new Error('grok structuredOutput is null')
    }
    if (value && typeof value === 'object' && Object.hasOwn(value, 'result') && value.type === 'result') {
      if (typeof value.result === 'string') {
        const embedded = extractJsonObjectFromText(value.result)
        if (embedded) return embedded
      }
      return value.result
    }
    return value
  }
  try {
    return unwrap(JSON.parse(text))
  } catch (error) {
    if (String(error.message || '').startsWith('grok ')) throw error
    const lines = text.split('\n').map(line => line.trim()).filter(Boolean)
    for (let index = lines.length - 1; index >= 0; index -= 1) {
      try {
        return unwrap(JSON.parse(lines[index]))
      } catch (inner) {
        if (String(inner.message || '').startsWith('grok ')) throw inner
      }
    }
    // Plain-text children (e.g. Gemini CLI without a JSON envelope) may emit
    // fenced or prose-wrapped JSON across multiple lines.
    const embedded = extractJsonObjectFromText(text)
    if (embedded) return unwrap(embedded)
    throw new Error('no JSON object in grok stdout')
  }
}

function writeJson(file, value) {
  writeFileSync(file, `${JSON.stringify(value, null, 2)}\n`, 'utf8')
}

function writeJsonAtomic(file, value) {
  const temporary = path.join(
    path.dirname(file),
    `.${path.basename(file)}.${process.pid}.${randomUUID()}.tmp`,
  )
  try {
    writeJson(temporary, value)
    renameSync(temporary, file)
  } finally {
    if (existsSync(temporary)) unlinkSync(temporary)
  }
}

function jsonClone(value, errorCode = 'RESULT_NOT_JSON') {
  try {
    const encoded = JSON.stringify(value)
    if (encoded === undefined) throw new Error('value is undefined or not JSON-serializable')
    return JSON.parse(encoded)
  } catch (error) {
    throw new RunnerError(errorCode, `Value is not JSON-serializable: ${error.message}`)
  }
}

function now() {
  return new Date().toISOString()
}

function makeRunId() {
  const stamp = now().replaceAll(/[-:.TZ]/g, '')
  return `gr_${stamp}_${randomUUID().slice(0, 8)}`
}

function spawnCapture(command, args, options) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, {
      cwd: options.cwd,
      env: options.env,
      shell: false,
      stdio: ['ignore', 'pipe', 'pipe'],
    })
    const stdout = []
    const stderr = []
    let stdoutRemainder = ''
    let callbackError = null
    const emitStdoutLines = (chunk, flush = false) => {
      if (!options.onStdoutLine || callbackError) return
      stdoutRemainder += chunk
      const lines = stdoutRemainder.split('\n')
      stdoutRemainder = flush ? '' : lines.pop()
      if (flush && lines.at(-1) === '') lines.pop()
      if (flush && stdoutRemainder) lines.push(stdoutRemainder)
      for (const line of lines) {
        if (!line) continue
        try {
          options.onStdoutLine(line)
        } catch (error) {
          callbackError = error
          break
        }
      }
    }
    child.stdout.on('data', chunk => {
      stdout.push(chunk)
      if (options.stdoutFile) {
        try { appendFileSync(options.stdoutFile, chunk) } catch { /* live tail is best-effort */ }
      }
      emitStdoutLines(chunk.toString('utf8'))
    })
    child.stderr.on('data', chunk => {
      stderr.push(chunk)
      if (options.stderrFile) {
        try { appendFileSync(options.stderrFile, chunk) } catch { /* live tail is best-effort */ }
      }
    })
    child.on('error', reject)
    child.on('close', (code, signal) => {
      emitStdoutLines('', true)
      if (callbackError) {
        reject(callbackError)
        return
      }
      resolve({
        code: code ?? 1,
        signal,
        stdout: Buffer.concat(stdout).toString('utf8'),
        stderr: Buffer.concat(stderr).toString('utf8'),
      })
    })
  })
}

function redactText(text, values) {
  let redacted = text
  for (const value of values) {
    if (value) redacted = redacted.split(value).join('[REDACTED]')
  }
  return redacted
}

function schemaProblems(value, schema, location = '$') {
  if (!schema || typeof schema !== 'object') return [`${location}: schema must be an object`]
  const problems = []
  const actualType = Array.isArray(value) ? 'array' : value === null ? 'null' : typeof value
  if (schema.type) {
    const allowed = Array.isArray(schema.type) ? schema.type : [schema.type]
    const matches = allowed.some(type => (
      type === actualType
      || (type === 'integer' && typeof value === 'number' && Number.isInteger(value))
      || (type === 'number' && typeof value === 'number' && Number.isFinite(value))
    ))
    if (!matches) problems.push(`${location}: expected ${allowed.join('|')}, got ${actualType}`)
  }
  if (schema.enum && !schema.enum.some(candidate => stableJson(candidate) === stableJson(value))) {
    problems.push(`${location}: value is not in enum`)
  }
  if (actualType === 'object') {
    for (const key of schema.required || []) {
      if (!Object.hasOwn(value, key)) problems.push(`${location}.${key}: required property missing`)
    }
    for (const [key, childSchema] of Object.entries(schema.properties || {})) {
      if (Object.hasOwn(value, key)) problems.push(...schemaProblems(value[key], childSchema, `${location}.${key}`))
    }
  }
  if (actualType === 'array' && schema.items) {
    value.forEach((item, index) => problems.push(...schemaProblems(item, schema.items, `${location}[${index}]`)))
  }
  return problems
}

function codexOutputSchema(schema) {
  const normalized = jsonClone(schema, 'SCHEMA_NOT_JSON')
  const visit = node => {
    if (!node || typeof node !== 'object' || Array.isArray(node)) return
    if (node.type === 'object' || node.properties) {
      if (node.additionalProperties === undefined) node.additionalProperties = false
      for (const child of Object.values(node.properties || {})) visit(child)
    }
    if (node.items) visit(node.items)
    for (const branch of [...(node.anyOf || []), ...(node.oneOf || []), ...(node.allOf || [])]) visit(branch)
  }
  visit(normalized)
  return normalized
}

function readArgs(options, cwd) {
  let raw = '{}'
  if (options.args_file !== undefined) {
    const file = path.resolve(cwd, options.args_file)
    if (!existsSync(file)) throw new RunnerError('ARGS_FILE_MISSING', `Args file does not exist: ${file}`)
    raw = readFileSync(file, 'utf8')
  } else if (options.args !== undefined) {
    raw = options.args
  }
  try {
    const parsed = JSON.parse(raw)
    if (parsed === null || typeof parsed !== 'object' || Array.isArray(parsed)) {
      throw new Error('top-level args must be a JSON object')
    }
    return parsed
  } catch (error) {
    throw new RunnerError('ARGS_INVALID', `Invalid JSON args: ${error.message}`)
  }
}

function assertExactKeys(value, expected, location) {
  const actual = Object.keys(value).sort()
  const wanted = [...expected].sort()
  if (stableJson(actual) !== stableJson(wanted)) {
    throw new RunnerError(
      'MODEL_PLAN_INVALID',
      `${location} keys must be exactly ${wanted.join(', ')}`,
    )
  }
}

function planObject(value, location, keys) {
  if (value === null || typeof value !== 'object' || Array.isArray(value)) {
    throw new RunnerError('MODEL_PLAN_INVALID', `${location} must be an object`)
  }
  assertExactKeys(value, keys, location)
  return value
}

function planString(value, location, maxLength = 160) {
  if (
    typeof value !== 'string'
    || !value
    || value.length > maxLength
    || /[\x00-\x1f\x7f]/.test(value)
  ) {
    throw new RunnerError(
      'MODEL_PLAN_INVALID',
      `${location} must be a non-empty control-free string of at most ${maxLength} characters`,
    )
  }
  return value
}

function planSha256(value, location) {
  if (typeof value !== 'string' || !SHA256_PATTERN.test(value)) {
    throw new RunnerError('MODEL_PLAN_INVALID', `${location} must be a lowercase 64-hex SHA-256`)
  }
  return value
}

function verifyPlanSource(provenance, location) {
  if (typeof provenance.source !== 'string' || !path.isAbsolute(provenance.source)) {
    throw new RunnerError('MODEL_PLAN_INVALID', `${location}.source must be an absolute path`)
  }
  if (!existsSync(provenance.source) || !statSync(provenance.source).isFile()) {
    throw new RunnerError('MODEL_PLAN_INVALID', `${location}.source is not a file: ${provenance.source}`)
  }
  const actual = hashText(readFileSync(provenance.source))
  if (actual !== provenance.sha256) {
    throw new RunnerError('MODEL_PLAN_INVALID', `${location}.sha256 does not match source bytes`)
  }
}

function verifyModelPlanReplay(document, compiler, router, sourceSpec) {
  const replayDir = mkdtempSync(path.join(tmpdir(), 'graph-run-model-plan-replay-'))
  const replayFile = path.join(replayDir, 'model-plan.json')
  try {
    const replay = spawnSync('python3', [
      compiler.source,
      '--router', router.source,
      '--spec', sourceSpec.source,
      '--output', replayFile,
    ], {
      encoding: 'utf8',
      env: process.env,
      shell: false,
      maxBuffer: 1024 * 1024,
      timeout: 30_000,
    })
    if (replay.error || replay.status !== 0 || !existsSync(replayFile)) {
      throw new RunnerError(
        'MODEL_PLAN_INVALID',
        'Model plan cannot be reproduced from its declared compiler, router, and source spec',
        {
          status: replay.status,
          signal: replay.signal,
          spawnError: replay.error ? replay.error.code || 'SPAWN_FAILED' : null,
        },
      )
    }
    let replayed
    try {
      replayed = JSON.parse(readFileSync(replayFile, 'utf8'))
    } catch {
      throw new RunnerError('MODEL_PLAN_INVALID', 'Replayed model plan is not valid JSON')
    }
    if (stableJson(replayed) !== stableJson(document)) {
      throw new RunnerError(
        'MODEL_PLAN_INVALID',
        'Model plan does not match replayed compiler/router output',
      )
    }
  } finally {
    rmSync(replayDir, { recursive: true, force: true })
  }
}

function readModelPlan(options, cwd) {
  if (options.model_plan === undefined) {
    return { document: null, serialized: null, hash: null, source: null }
  }
  const file = path.resolve(cwd, options.model_plan)
  if (!existsSync(file) || !statSync(file).isFile()) {
    throw new RunnerError('MODEL_PLAN_MISSING', `Model plan does not exist: ${file}`)
  }
  let document
  try {
    document = JSON.parse(readFileSync(file, 'utf8'))
  } catch (error) {
    throw new RunnerError('MODEL_PLAN_INVALID', `Invalid model plan JSON: ${error.message}`)
  }
  if (document === null || typeof document !== 'object' || Array.isArray(document)) {
    throw new RunnerError('MODEL_PLAN_INVALID', 'Model plan must be a JSON object')
  }
  if (document.schema_version !== MODEL_PLAN_SCHEMA) {
    throw new RunnerError(
      'MODEL_PLAN_INVALID',
      `Unsupported model plan schema_version: ${document.schema_version}`,
    )
  }
  assertExactKeys(document, ['schema_version', 'compiler', 'router', 'source_spec', 'nodes'], 'model plan')
  const compiler = planObject(
    document.compiler,
    'model plan compiler',
    ['name', 'version', 'source', 'sha256'],
  )
  planString(compiler.name, 'model plan compiler.name')
  planString(compiler.version, 'model plan compiler.version')
  planSha256(compiler.sha256, 'model plan compiler.sha256')
  if (compiler.name !== MODEL_PLAN_COMPILER || compiler.version !== RUNNER_VERSION) {
    throw new RunnerError('MODEL_PLAN_INVALID', 'Unknown model plan compiler identity')
  }
  verifyPlanSource(compiler, 'model plan compiler')

  const router = planObject(
    document.router,
    'model plan router',
    ['name', 'version', 'source', 'sha256'],
  )
  planString(router.name, 'model plan router.name')
  planString(router.version, 'model plan router.version')
  planSha256(router.sha256, 'model plan router.sha256')
  if (router.name !== MODEL_PLAN_ROUTER) {
    throw new RunnerError('MODEL_PLAN_INVALID', 'Unknown model plan router identity')
  }
  verifyPlanSource(router, 'model plan router')

  const sourceSpec = planObject(
    document.source_spec,
    'model plan source_spec',
    ['source', 'sha256'],
  )
  planSha256(sourceSpec.sha256, 'model plan source_spec.sha256')
  verifyPlanSource(sourceSpec, 'model plan source_spec')

  const nodes = planObject(document.nodes, 'model plan nodes', Object.keys(document.nodes || {}))
  if (Object.keys(nodes).length === 0) {
    throw new RunnerError('MODEL_PLAN_INVALID', 'Model plan nodes must not be empty')
  }
  for (const [name, entry] of Object.entries(document.nodes)) {
    planString(name, 'model plan node name')
    planObject(entry, `model plan node ${name}`, [
      'task', 'role', 'model', 'effort',
      'model_requested', 'effort_requested', 'model_observed', 'effort_observed',
      'observation_status', 'recommendation', 'recommendation_sha256',
    ])
    for (const field of ['task', 'role', 'model', 'model_requested']) {
      planString(entry[field], `model plan node ${name}.${field}`)
    }
    if (!EFFORTS.has(entry.effort)) {
      throw new RunnerError('MODEL_PLAN_INVALID', `Model plan node ${name} has unsupported effort`)
    }
    if (entry.model_requested !== entry.model || entry.effort_requested !== entry.effort) {
      throw new RunnerError('MODEL_PLAN_INVALID', `Model plan node ${name} requested route is inconsistent`)
    }
    if (
      entry.model_observed !== null
      || entry.effort_observed !== null
      || entry.observation_status !== 'requested_not_verified'
    ) {
      throw new RunnerError('MODEL_PLAN_INVALID', `Model plan node ${name} has invalid observation state`)
    }
    const recommendation = planObject(entry.recommendation, `model plan node ${name}.recommendation`, [
      'task', 'role', 'model', 'effort', 'route', 'model_effort_selectable',
      'router_version', 'decision_source', 'evidence_tier',
    ])
    for (const field of [
      'task', 'role', 'model', 'router_version', 'decision_source', 'evidence_tier',
    ]) {
      planString(recommendation[field], `model plan node ${name}.recommendation.${field}`)
    }
    if (!EFFORTS.has(recommendation.effort)) {
      throw new RunnerError('MODEL_PLAN_INVALID', `Model plan node ${name} recommendation has unsupported effort`)
    }
    if (recommendation.route !== 'DIRECT' || recommendation.model_effort_selectable !== true) {
      throw new RunnerError('MODEL_PLAN_INVALID', `Model plan node ${name} recommendation is not selectable DIRECT`)
    }
    if (recommendation.router_version !== router.version) {
      throw new RunnerError('MODEL_PLAN_INVALID', `Model plan node ${name} router version is inconsistent`)
    }
    for (const field of ['task', 'role', 'model', 'effort']) {
      if (entry[field] !== recommendation[field]) {
        throw new RunnerError('MODEL_PLAN_INVALID', `Model plan node ${name}.${field} conflicts with recommendation`)
      }
    }
    planSha256(entry.recommendation_sha256, `model plan node ${name}.recommendation_sha256`)
    if (hashText(stableJson(recommendation)) !== entry.recommendation_sha256) {
      throw new RunnerError('MODEL_PLAN_INVALID', `Model plan node ${name} recommendation SHA mismatch`)
    }
  }
  verifyModelPlanReplay(document, compiler, router, sourceSpec)
  const normalized = jsonClone(document, 'MODEL_PLAN_INVALID')
  const serialized = `${JSON.stringify(normalized, null, 2)}\n`
  return {
    document: normalized,
    serialized,
    hash: hashText(serialized),
    source: realpathSync(file),
  }
}

function readLifecycleState(options, cwd) {
  if (options.lifecycle_state === undefined) return { nodes: {} }
  const file = path.resolve(cwd, options.lifecycle_state)
  if (!existsSync(file) || !statSync(file).isFile()) {
    throw new RunnerError('LIFECYCLE_STATE_MISSING', `Lifecycle state does not exist: ${file}`)
  }
  let document
  try {
    document = JSON.parse(readFileSync(file, 'utf8'))
  } catch (error) {
    throw new RunnerError('LIFECYCLE_STATE_INVALID', `Invalid lifecycle state JSON: ${error.message}`)
  }
  if (document === null || typeof document !== 'object' || Array.isArray(document)) {
    throw new RunnerError('LIFECYCLE_STATE_INVALID', 'Lifecycle state must be a JSON object')
  }
  const nodes = document.nodes
  if (nodes === null || typeof nodes !== 'object' || Array.isArray(nodes)) {
    throw new RunnerError('LIFECYCLE_STATE_INVALID', 'Lifecycle state nodes must be an object')
  }
  const normalized = {}
  for (const [name, entry] of Object.entries(nodes)) {
    if (!LIFECYCLE_NODE_IDS.includes(name)) {
      throw new RunnerError('LIFECYCLE_STATE_INVALID', `Unknown lifecycle node: ${name}`)
    }
    if (entry === null || typeof entry !== 'object' || Array.isArray(entry)) {
      throw new RunnerError('LIFECYCLE_STATE_INVALID', `Lifecycle node ${name} must be an object`)
    }
    if (!LIFECYCLE_STATUSES.has(entry.status)) {
      throw new RunnerError('LIFECYCLE_STATE_INVALID', `Invalid status for ${name}`)
    }
    if (entry.status === 'PASS') {
      if (typeof entry.receipt_sha256 !== 'string' || !SHA256_PATTERN.test(entry.receipt_sha256)) {
        throw new RunnerError('LIFECYCLE_STATE_INVALID', `PASS node ${name} requires receipt_sha256`)
      }
    }
    normalized[name] = {
      status: entry.status,
      ...(entry.receipt_sha256 ? { receipt_sha256: entry.receipt_sha256 } : {}),
    }
  }
  return { nodes: normalized, source: realpathSync(file) }
}

function nodeLabel(value, field) {
  if (value === undefined || value === null) return null
  if (typeof value !== 'string' || !value || value.length > 160 || /[\x00-\x1f\x7f]/.test(value)) {
    throw new RunnerError(
      'AGENT_OPTIONS_INVALID',
      `${field} must be a non-empty single-line string (max 160 chars)`,
    )
  }
  return value
}

function publicNodeLabel(value, field, prompt) {
  const label = nodeLabel(value, field)
  if (label === null || !prompt) return label
  if (label === prompt) {
    throw new RunnerError('AGENT_LABEL_EQUALS_PROMPT', `${field} must not equal the raw agent prompt`)
  }
  return label.includes(prompt) ? redactText(label, [prompt]) : label
}

function resolveNodeOptions(options, nodeId, context, prompt) {
  const lookupName = nodeLabel(options.name, 'name')
  const publicName = publicNodeLabel(lookupName, 'name', prompt)
  if (context.modelPlan !== null && !lookupName) {
    throw new RunnerError('MODEL_PLAN_NODE_NAME_REQUIRED', 'agent name is required when --model-plan is used')
  }
  const planEntry = context.modelPlan !== null && Object.hasOwn(context.modelPlan.nodes, lookupName)
    ? context.modelPlan.nodes[lookupName]
    : null
  if (context.modelPlan !== null && !planEntry) {
    throw new RunnerError('MODEL_PLAN_NODE_MISSING', `Model plan has no node named ${publicName}`)
  }
  for (const field of ['task', 'role', 'model', 'effort']) {
    if (planEntry && options[field] !== undefined && options[field] !== planEntry[field]) {
      throw new RunnerError('MODEL_PLAN_CONFLICT', `agent ${field} conflicts with model plan node ${publicName}`)
    }
  }
  const task = options.task ?? planEntry?.task
  const role = options.role ?? planEntry?.role
  const model = options.model ?? planEntry?.model
  const effort = options.effort ?? planEntry?.effort ?? null
  if (effort !== null && (typeof effort !== 'string' || !EFFORTS.has(effort))) {
    throw new RunnerError('AGENT_OPTIONS_INVALID', 'effort must be one of none, low, medium, high, max, ultra, or xhigh')
  }
  return {
    publicOptions: {
      name: publicName ?? nodeId,
      task: publicNodeLabel(task, 'task', prompt),
      role: publicNodeLabel(role, 'role', prompt),
      model_requested: publicNodeLabel(model, 'model', prompt),
      effort_requested: publicNodeLabel(effort, 'effort', prompt),
      model_observed: null,
      effort_observed: null,
      observation_status: model || effort ? 'requested_not_verified' : 'not_requested',
    },
    modelArgument: model ?? null,
    effortArgument: effort,
  }
}

function resolveResumeDir(resumeFrom, stateDir, cwd) {
  if (!resumeFrom) return null
  const byRunId = path.join(stateDir, 'runs', resumeFrom)
  const byPath = path.resolve(cwd, resumeFrom)
  const candidate = existsSync(byRunId) ? byRunId : byPath
  if (!existsSync(candidate) || !statSync(candidate).isDirectory()) {
    throw new RunnerError('RESUME_RUN_MISSING', `Resume run does not exist: ${resumeFrom}`)
  }
  return candidate
}

function loadResumeRecords(resumeDir) {
  const records = new Map()
  if (!resumeDir) return records
  const nodesDir = path.join(resumeDir, 'nodes')
  if (!existsSync(nodesDir)) return records
  for (const name of readdirSync(nodesDir).sort()) {
    if (!name.endsWith('.json')) continue
    const record = JSON.parse(readFileSync(path.join(nodesDir, name), 'utf8'))
    if (!['success', 'cache_hit'].includes(record.status)) continue
    if (!record.signatureHash || record.value === undefined) continue
    const candidates = records.get(record.signatureHash) || []
    candidates.push(record)
    records.set(record.signatureHash, candidates)
  }
  return records
}

function createRuntime(context) {
  let nodeCounter = 0
  let journalSequence = 0
  let eventSequence = 0
  let currentPhase = null
  let liveHeaderShown = false
  const issuedAgentCalls = []
  let agentCallsClosed = false
  const cache = { hits: 0, misses: 0 }
  const liveStatus = {
    schema_version: 'codexchild.live-status.v1',
    run_id: context.runId,
    status: 'running',
    started_at: now(),
    updated_at: now(),
    nodes: {},
  }

  function persistLiveStatus() {
    liveStatus.updated_at = now()
    writeJsonAtomic(context.liveStatusFile, liveStatus)
  }

  function emitEvent(event, data = {}) {
    eventSequence += 1
    appendFileSync(context.eventsFile, `${JSON.stringify({
      schema_version: 'codexchild.events.v1',
      sequence: eventSequence,
      at: now(),
      event,
      run_id: context.runId,
      ...jsonClone(data, 'EVENT_NOT_JSON'),
    })}\n`)
  }

  function nodeEventData(nodeId, nodePhase, nodeOptions) {
    return {
      node_id: nodeId,
      name: nodeOptions.name,
      task: nodeOptions.task,
      role: nodeOptions.role,
      phase: nodePhase,
      model_requested: nodeOptions.model_requested,
      effort_requested: nodeOptions.effort_requested,
      model_observed: nodeOptions.model_observed,
      effort_observed: nodeOptions.effort_observed,
      observation_status: nodeOptions.observation_status,
    }
  }

  function renderLiveNode(node) {
    if (!liveHeaderShown) {
      process.stderr.write(
        `CodexChild Run ${context.runId}\n`
        + 'NODE\tTASK\tROLE\tMODEL_REQ\tEFFORT_REQ\tMODEL_OBS\tEFFORT_OBS\tOBS_STATUS\tSTATUS\tELAPSED\n',
      )
      liveHeaderShown = true
    }
    process.stderr.write([
      node.node_id,
      node.task ?? node.name,
      node.role ?? '-',
      node.model_requested ?? '-',
      node.effort_requested ?? '-',
      node.model_observed ?? '-',
      node.effort_observed ?? '-',
      node.observation_status,
      node.status,
      `${node.elapsed_ms}ms`,
    ].join('\t') + '\n')
  }

  function updateLiveNode(nodeId, nodePhase, nodeOptions, status, startedMs, lastActivity = null) {
    const node = {
      ...nodeEventData(nodeId, nodePhase, nodeOptions),
      kind: 'agent',
      selectable: true,
      status,
      elapsed_ms: Math.max(0, Date.now() - startedMs),
      ...(lastActivity === null ? {} : { last_activity: lastActivity }),
    }
    liveStatus.nodes[nodeId] = node
    persistLiveStatus()
    renderLiveNode(node)
    syncLifecycleFromAgent(nodeId, nodePhase, status)
  }

  function syncLifecycleFromAgent(nodeId, nodePhase, status) {
    if (!LIFECYCLE_NODE_IDS.includes(nodePhase)) return
    const lifecycle = liveStatus.nodes[nodePhase]
    if (!lifecycle || lifecycle.kind !== 'lifecycle') return
    const mapped = status === 'done' ? 'PASS' : status === 'failed' ? 'FAIL' : status
    liveStatus.nodes[nodePhase] = {
      ...lifecycle,
      status: mapped,
      running_agent: nodeId,
    }
    persistLiveStatus()
    renderLiveNode(liveStatus.nodes[nodePhase])
  }

  function seedLifecycleNodes() {
    const nodeIds = LIFECYCLE_NODE_IDS
    for (const nodeId of nodeIds) {
      const overlay = context.lifecycleState?.nodes?.[nodeId] || {}
      const node = {
        node_id: nodeId,
        kind: 'lifecycle',
        selectable: true,
        name: nodeId,
        task: nodeId,
        role: 'lifecycle',
        phase: nodeId,
        status: overlay.status || 'pending',
        elapsed_ms: 0,
        observation_status: 'not_requested',
        ...(overlay.receipt_sha256 ? { receipt_sha256: overlay.receipt_sha256 } : {}),
      }
      liveStatus.nodes[nodeId] = node
      renderLiveNode(node)
    }
    persistLiveStatus()
    emitEvent('lifecycle_seed', { node_ids: nodeIds })
  }

  function observedString(value) {
    return typeof value === 'string'
      && value.length > 0
      && value.length <= 160
      && !/[\x00-\x1f\x7f]/.test(value)
      ? value
      : null
  }

  function refreshObservationStatus(nodeOptions) {
    const requestedAxes = []
    if (nodeOptions.model_requested) {
      requestedAxes.push({ requested: nodeOptions.model_requested, observed: nodeOptions.model_observed })
    }
    if (nodeOptions.effort_requested) {
      requestedAxes.push({ requested: nodeOptions.effort_requested, observed: nodeOptions.effort_observed })
    }
    if (requestedAxes.length === 0) {
      nodeOptions.observation_status = 'not_requested'
    } else if (requestedAxes.some(axis => !axis.observed)) {
      nodeOptions.observation_status = 'requested_not_verified'
    } else if (requestedAxes.some(axis => axis.requested !== axis.observed)) {
      nodeOptions.observation_status = 'observed_mismatch'
    } else {
      nodeOptions.observation_status = 'observed'
    }
  }

  function handleCodexEventLine(line, nodeId, nodePhase, nodeOptions, startedMs) {
    let providerEvent
    try {
      providerEvent = JSON.parse(line)
    } catch {
      return
    }
    if (providerEvent === null || typeof providerEvent !== 'object' || Array.isArray(providerEvent)) return
    const providerEventType = observedString(providerEvent.type)
    if (!providerEventType) return
    const itemType = observedString(providerEvent.item?.type)
    const modelObserved = observedString(
      providerEvent.model ?? providerEvent.model_id ?? providerEvent.resolved_model ?? providerEvent.item?.model,
    )
    const effortObserved = observedString(
      providerEvent.effort ?? providerEvent.reasoning_effort ?? providerEvent.item?.effort,
    )
    if (modelObserved) nodeOptions.model_observed = modelObserved
    if (effortObserved) nodeOptions.effort_observed = effortObserved
    refreshObservationStatus(nodeOptions)
    const usage = {}
    if (providerEvent.usage && typeof providerEvent.usage === 'object') {
      for (const [key, value] of Object.entries(providerEvent.usage)) {
        if (typeof value === 'number' && Number.isFinite(value)) usage[key] = value
      }
    }
    emitEvent('node_activity', {
      ...nodeEventData(nodeId, nodePhase, nodeOptions),
      provider_event: providerEventType,
      ...(itemType === null ? {} : { item_type: itemType }),
      ...(Object.keys(usage).length ? { usage } : {}),
      elapsed_ms: Math.max(0, Date.now() - startedMs),
    })
    updateLiveNode(nodeId, nodePhase, nodeOptions, 'running', startedMs, providerEventType)
  }

  function startRun(data = {}) {
    seedLifecycleNodes()
    persistLiveStatus()
    emitEvent('run_start', data)
  }

  function finishRun(status, data = {}) {
    liveStatus.status = status
    liveStatus.finished_at = now()
    persistLiveStatus()
    emitEvent('run_end', { status, ...data })
  }

  function journal(event, data = {}) {
    journalSequence += 1
    appendFileSync(context.journalFile, `${JSON.stringify({
      sequence: journalSequence,
      at: now(),
      event,
      ...jsonClone(data, 'JOURNAL_NOT_JSON'),
    })}\n`)
  }

  function writeNode(record) {
    writeJson(path.join(context.nodesDir, `${record.nodeId}.json`), record)
  }

  async function runAgent(prompt, options = {}) {
    if (typeof prompt !== 'string') throw new RunnerError('AGENT_PROMPT_INVALID', 'agent prompt must be a string')
    if (options === null || typeof options !== 'object' || Array.isArray(options)) {
      throw new RunnerError('AGENT_OPTIONS_INVALID', 'agent options must be an object')
    }
    const nodePhase = publicNodeLabel(options.phase ?? currentPhase, 'phase', prompt)
    if (context.requireLifecycle && !LIFECYCLE_NODE_IDS.includes(nodePhase)) {
      const owner = liveStatus.nodes.OWNER_GATE
      if (!owner || owner.status !== 'PASS') {
        throw new RunnerError('OWNER_GATE_NOT_PASSED', 'Execution nodes require OWNER_GATE PASS')
      }
    }
    nodeCounter += 1
    const nodeId = `node-${String(nodeCounter).padStart(4, '0')}`
    const resolvedOptions = resolveNodeOptions(options, nodeId, context, prompt)
    const nodeOptions = resolvedOptions.publicOptions
    const modelArgument = resolvedOptions.modelArgument
    const effortArgument = resolvedOptions.effortArgument
    const startedMs = Date.now()
    const schema = options.schema === undefined ? null : jsonClone(options.schema, 'SCHEMA_NOT_JSON')
    const promptHash = hashText(prompt)
    const schemaHash = schema === null ? null : hashText(stableJson(schema))
    const signature = {
      version: 3,
      promptHash,
      schemaHash,
      cwdHash: context.cwdHash,
      sandboxHash: context.sandboxHash,
      inputHash: context.argsHash,
      scriptHash: context.scriptHash,
      modelPlanHash: context.modelPlanHash,
      runnerVersion: context.runnerVersion,
      runnerHash: context.runnerHash,
      modelHash: modelArgument === null ? null : hashText(modelArgument),
      effortHash: effortArgument === null ? null : hashText(effortArgument),
    }
    const signatureHash = hashText(stableJson(signature))
    const prior = (context.resumeRecords.get(signatureHash) || []).find(
      record => stableJson(record.signature) === stableJson(signature),
    )

    emitEvent('node_queued', {
      ...nodeEventData(nodeId, nodePhase, nodeOptions),
      status: 'queued',
      elapsed_ms: 0,
    })
    updateLiveNode(nodeId, nodePhase, nodeOptions, 'queued', startedMs)
    emitEvent('node_start', {
      ...nodeEventData(nodeId, nodePhase, nodeOptions),
      status: 'running',
      elapsed_ms: Math.max(0, Date.now() - startedMs),
    })
    updateLiveNode(nodeId, nodePhase, nodeOptions, 'running', startedMs)
    journal('node_start', { nodeId, phase: nodePhase, signature })
    if (prior) {
      cache.hits += 1
      const record = {
        nodeId,
        phase: nodePhase,
        ...nodeOptions,
        status: 'cache_hit',
        signature,
        signatureHash,
        sourceRunId: context.resumeRunId,
        sourceNodeId: prior.nodeId,
        value: prior.value,
        completedAt: now(),
      }
      writeNode(record)
      appendFileSync(context.cacheFile, `${JSON.stringify({
        nodeId,
        status: 'hit',
        signature,
        signatureHash,
        sourceRunId: context.resumeRunId,
        sourceNodeId: prior.nodeId,
      })}\n`)
      journal('node_cache_hit', { nodeId, sourceRunId: context.resumeRunId, sourceNodeId: prior.nodeId })
      emitEvent('node_end', {
        ...nodeEventData(nodeId, nodePhase, nodeOptions),
        status: 'cache_hit',
        elapsed_ms: Math.max(0, Date.now() - startedMs),
      })
      updateLiveNode(nodeId, nodePhase, nodeOptions, 'done', startedMs, 'cache_hit')
      return jsonClone(prior.value)
    }

    cache.misses += 1
    const failNode = (code, message, details = undefined) => {
      const errorRecord = {
        code,
        message,
        ...(details === undefined ? {} : { details: jsonClone(details) }),
      }
      writeNode({
        nodeId,
        phase: nodePhase,
        ...nodeOptions,
        status: 'failed',
        signature,
        signatureHash,
        error: errorRecord,
        completedAt: now(),
      })
      appendFileSync(context.cacheFile, `${JSON.stringify({
        nodeId,
        status: 'miss_failed',
        signature,
        signatureHash,
        errorCode: code,
      })}\n`)
      journal('node_failed', { nodeId, code })
      emitEvent('node_failed', {
        ...nodeEventData(nodeId, nodePhase, nodeOptions),
        status: 'failed',
        code,
        elapsed_ms: Math.max(0, Date.now() - startedMs),
      })
      updateLiveNode(nodeId, nodePhase, nodeOptions, 'failed', startedMs, code)
      return new RunnerError(code, message, details)
    }
    const nodeTranscriptDir = path.join(context.transcriptDir, nodeId)
    mkdirSync(nodeTranscriptDir, { recursive: true })
    const lastMessageFile = path.join(nodeTranscriptDir, 'last-message.txt')
    const schemaFile = schema === null ? null : path.join(nodeTranscriptDir, 'output-schema.json')
    if (schemaFile) writeJson(schemaFile, codexOutputSchema(schema))
    const backend = childBackendForModel(modelArgument)
    const wiredEffort = providerEffort(backend, effortArgument)
    const promptFile = path.join(nodeTranscriptDir, 'prompt.txt')
    const schemaPrompt = schemaFile
      ? `${prompt}\n\nReturn only JSON matching this schema:\n${JSON.stringify(codexOutputSchema(schema), null, 2)}\n`
      : prompt
    const stdoutPrompt = backend === 'codex' ? prompt : schemaPrompt
    writeFileSync(promptFile, stdoutPrompt, 'utf8')

    const spawnSpec = {
      grok: {
        bin: context.grokBin,
        args: [
          '--cwd', context.cwd,
          '--sandbox', context.sandbox,
          '--output-format', 'json',
          '--always-approve',
          '--disable-web-search',
          '--prompt-file', promptFile,
          '--permission-mode', 'bypassPermissions',
          '--max-turns', '40',
          '--verbatim',
          ...(modelArgument ? ['--model', modelArgument] : []),
          ...(wiredEffort ? ['--reasoning-effort', wiredEffort] : []),
        ],
        env: { ...process.env },
        spawnCode: 'GROK_CLI_SPAWN_FAILED',
        spawnMessage: 'Could not spawn Grok CLI',
        childCode: 'GROK_CHILD_FAILED',
        outputCode: 'GROK_OUTPUT_INVALID',
      },
      claude: {
        bin: context.claudeBin,
        args: [
          '-p', stdoutPrompt,
          '--output-format', 'json',
          '--dangerously-skip-permissions',
          ...(modelArgument ? ['--model', modelArgument] : []),
          ...(wiredEffort ? ['--effort', wiredEffort] : []),
        ],
        env: { ...process.env },
        spawnCode: 'CLAUDE_CLI_SPAWN_FAILED',
        spawnMessage: 'Could not spawn Claude CLI',
        childCode: 'CLAUDE_CHILD_FAILED',
        outputCode: 'CLAUDE_OUTPUT_INVALID',
      },
      gemini: {
        bin: context.geminiBin,
        args: [
          '-p', stdoutPrompt,
          '-y',
          ...(modelArgument ? ['--model', modelArgument] : []),
        ],
        env: { ...process.env },
        spawnCode: 'GEMINI_CLI_SPAWN_FAILED',
        spawnMessage: 'Could not spawn Gemini CLI',
        childCode: 'GEMINI_CHILD_FAILED',
        outputCode: 'GEMINI_OUTPUT_INVALID',
      },
      codex: {
        bin: context.codexBin,
        args: [
          'exec',
          '--ephemeral',
          '--sandbox', context.sandbox,
          '-C', context.cwd,
          '--json',
          ...(modelArgument ? ['--model', modelArgument] : []),
          ...(wiredEffort ? ['-c', `model_reasoning_effort="${wiredEffort}"`] : []),
          ...(schemaFile ? ['--output-schema', schemaFile] : []),
          '--output-last-message', lastMessageFile,
          prompt,
        ],
        env: { ...process.env, CODEX_HOME: context.codexHome },
        spawnCode: 'CODEX_CLI_SPAWN_FAILED',
        spawnMessage: 'Could not spawn Codex CLI',
        childCode: 'CODEX_CHILD_FAILED',
        outputCode: 'CODEX_LAST_MESSAGE_MISSING',
      },
    }
    const spec = spawnSpec[backend] || spawnSpec.codex
    const childBin = spec.bin
    const childArgs = spec.args
    const childEnv = spec.env
    const spawnCode = spec.spawnCode
    const spawnMessage = spec.spawnMessage
    const redactedArgs = childArgs.map(argument => {
      if (argument === prompt) return `<prompt sha256:${promptHash}>`
      return redactText(argument, [prompt])
    })
    const commandMetadata = {
      backend,
      executable: path.basename(childBin),
      argv: redactedArgs,
      cwd: context.cwd,
      environment: backend === 'codex' ? { CODEX_HOME: context.codexHome } : {},
      nodeId,
      phase: nodePhase,
      ...nodeOptions,
    }
    writeJson(path.join(nodeTranscriptDir, 'command.json'), commandMetadata)

    let child
    try {
      // 라이브 전사: 자식이 도는 동안 stdout/stderr를 즉시 transcript 파일로 흘린다.
      writeFileSync(path.join(nodeTranscriptDir, 'stdout.txt'), '', 'utf8')
      writeFileSync(path.join(nodeTranscriptDir, 'stderr.txt'), '', 'utf8')
      child = await spawnCapture(childBin, childArgs, {
        cwd: context.cwd,
        env: childEnv,
        stdoutFile: path.join(nodeTranscriptDir, 'stdout.txt'),
        stderrFile: path.join(nodeTranscriptDir, 'stderr.txt'),
        onStdoutLine: line => handleCodexEventLine(
          line,
          nodeId,
          nodePhase,
          nodeOptions,
          startedMs,
        ),
      })
    } catch (error) {
      throw failNode(spawnCode, `${spawnMessage}: ${error.message}`)
    }
    writeFileSync(path.join(nodeTranscriptDir, 'stdout.txt'), child.stdout, 'utf8')
    writeFileSync(path.join(nodeTranscriptDir, 'stderr.txt'), child.stderr, 'utf8')
    if (child.code !== 0) {
      const details = {
        nodeId,
        backend,
        exitCode: child.code,
        signal: child.signal,
        stderr: redactText(child.stderr, [prompt]),
      }
      const failCode = spec.childCode
      throw failNode(failCode, `${backend} child exited with status ${child.code}`, details)
    }
    if (backend !== 'codex') {
      try {
        const extracted = schema === null ? child.stdout.trim() : extractGrokStructuredValue(child.stdout)
        writeFileSync(
          lastMessageFile,
          typeof extracted === 'string' ? extracted : `${JSON.stringify(extracted)}\n`,
          'utf8',
        )
      } catch (error) {
        throw failNode(spec.outputCode, `${backend} child did not emit usable output: ${error.message}`, { nodeId })
      }
    }
    if (!existsSync(lastMessageFile)) {
      throw failNode(spec.outputCode, `${backend} child did not write last-message`, { nodeId })
    }

    const raw = readFileSync(lastMessageFile, 'utf8')
    let value = raw
    if (schema !== null) {
      try {
        value = JSON.parse(raw)
      } catch (error) {
        throw failNode('STRUCTURED_OUTPUT_INVALID', `Structured output is not valid JSON: ${error.message}`, { nodeId })
      }
      const problems = schemaProblems(value, schema)
      if (problems.length) {
        throw failNode('STRUCTURED_OUTPUT_SCHEMA_MISMATCH', 'Structured output does not match schema', {
          nodeId,
          problems,
        })
      }
    }
    value = jsonClone(value)
    const record = {
      nodeId,
      phase: nodePhase,
      ...nodeOptions,
      status: 'success',
      signature,
      signatureHash,
      value,
      commandMetadata: path.relative(context.runDir, path.join(nodeTranscriptDir, 'command.json')),
      completedAt: now(),
    }
    writeNode(record)
    appendFileSync(context.cacheFile, `${JSON.stringify({
      nodeId,
      status: 'miss',
      signature,
      signatureHash,
    })}\n`)
    journal('node_end', { nodeId, status: 'success' })
    emitEvent('node_end', {
      ...nodeEventData(nodeId, nodePhase, nodeOptions),
      status: 'success',
      elapsed_ms: Math.max(0, Date.now() - startedMs),
    })
    updateLiveNode(nodeId, nodePhase, nodeOptions, 'done', startedMs, 'success')
    return value
  }

  function agent(prompt, options = {}) {
    if (agentCallsClosed) {
      throw new RunnerError('AGENT_CALLS_CLOSED', 'agent() cannot be called after workflow settlement')
    }
    const callNumber = issuedAgentCalls.length + 1
    const promise = runAgent(prompt, options)
    const call = {
      callNumber,
      consumed: false,
      settlement: null,
    }
    call.settlement = promise.then(
      () => ({ status: 'fulfilled' }),
      error => ({ status: 'rejected', code: error.code || 'AGENT_FAILED' }),
    )
    issuedAgentCalls.push(call)
    const consume = () => {
      call.consumed = true
    }
    return {
      then(onFulfilled, onRejected) {
        consume()
        return promise.then(onFulfilled, onRejected)
      },
      catch(onRejected) {
        consume()
        return promise.catch(onRejected)
      },
      finally(onFinally) {
        consume()
        return promise.finally(onFinally)
      },
      [Symbol.toStringTag]: 'Promise',
    }
  }

  async function settleAgentCalls({ requireConsumed = true } = {}) {
    const settlements = []
    let settledCount = 0
    while (true) {
      while (settledCount < issuedAgentCalls.length) {
        const batch = issuedAgentCalls.slice(settledCount)
        const batchSettlements = await Promise.all(batch.map(call => call.settlement))
        settlements.push(...batchSettlements)
        settledCount += batch.length
      }
      await new Promise(resolve => setImmediate(resolve))
      if (settledCount === issuedAgentCalls.length) break
    }
    agentCallsClosed = true
    if (!requireConsumed) return settlements
    const unconsumed = issuedAgentCalls
      .map((call, index) => ({ call, settlement: settlements[index] }))
      .filter(item => !item.call.consumed)
      .map(item => ({
        call: item.call.callNumber,
        status: item.settlement.status,
        ...(item.settlement.code ? { code: item.settlement.code } : {}),
      }))
    if (unconsumed.length) {
      throw new RunnerError(
        'AGENT_RESULT_UNCONSUMED',
        `${unconsumed.length} agent() result(s) were not consumed by await or Promise handling`,
        { calls: unconsumed },
      )
    }
    return settlements
  }

  async function parallel(thunks) {
    if (!Array.isArray(thunks) || thunks.some(thunk => typeof thunk !== 'function')) {
      throw new RunnerError('PARALLEL_INPUT_INVALID', 'parallel expects an array of thunks')
    }
    return Promise.all(thunks.map(async (thunk, slot) => {
      try {
        return await thunk()
      } catch (error) {
        journal('parallel_slot_failed', {
          slot,
          code: error.code || 'THUNK_FAILED',
          message: error.message,
        })
        return null
      }
    }))
  }

  async function pipeline(thunks) {
    if (!Array.isArray(thunks) || thunks.some(thunk => typeof thunk !== 'function')) {
      throw new RunnerError('PIPELINE_INPUT_INVALID', 'pipeline expects an array of thunks')
    }
    const values = []
    let previous
    for (let index = 0; index < thunks.length; index += 1) {
      previous = await thunks[index](previous, index)
      values.push(previous)
    }
    return values
  }

  function phase(name) {
    if (typeof name !== 'string' || !name) throw new RunnerError('PHASE_INVALID', 'phase expects a non-empty string')
    currentPhase = name
    journal('phase', { phase: name })
    return name
  }

  function log(...values) {
    journal('log', { values })
  }

  return {
    agent,
    parallel,
    pipeline,
    phase,
    log,
    journal,
    cache,
    startRun,
    finishRun,
    settleAgentCalls,
  }
}

async function execute(options) {
  const nodeMajor = Number(process.versions.node.split('.')[0])
  if (nodeMajor < 22) throw new RunnerError('NODE_VERSION_UNSUPPORTED', 'codex_runner.mjs requires Node 22 or newer')

  const requestedCwd = path.resolve(options.cwd)
  if (!existsSync(requestedCwd) || !statSync(requestedCwd).isDirectory()) {
    throw new RunnerError('CWD_INVALID', `Working directory does not exist: ${requestedCwd}`)
  }
  const cwd = realpathSync(requestedCwd)
  const requestedScript = path.resolve(cwd, options.script)
  const stateDir = path.resolve(cwd, options.state_dir)
  const requestedCodexHome = path.resolve(options.codex_home)
  const codexHome = existsSync(requestedCodexHome) ? realpathSync(requestedCodexHome) : requestedCodexHome
  const requestedCodexBin = options.codex_bin.includes(path.sep) ? path.resolve(options.codex_bin) : options.codex_bin
  const codexBin = requestedCodexBin.includes(path.sep) && existsSync(requestedCodexBin)
    ? realpathSync(requestedCodexBin)
    : requestedCodexBin
  const grokBin = resolveBinary(options.grok_bin)
  const claudeBin = resolveBinary(options.claude_bin)
  const geminiBin = resolveBinary(options.gemini_bin)
  const args = readArgs(options, cwd)
  const modelPlan = readModelPlan(options, cwd)
  const lifecycleState = readLifecycleState(options, cwd)
  if (!existsSync(requestedScript) || !statSync(requestedScript).isFile()) {
    throw new RunnerError('SCRIPT_MISSING', `Workflow script does not exist: ${requestedScript}`)
  }
  const scriptFile = realpathSync(requestedScript)

  const source = readFileSync(scriptFile, 'utf8')
  const runnerHash = hashText(readFileSync(RUNNER_FILE))
  const scriptHash = hashText(source)
  const argsHash = hashText(stableJson(args))
  const runId = makeRunId()
  const runDir = path.join(stateDir, 'runs', runId)
  const transcriptDir = path.join(runDir, 'transcripts')
  const nodesDir = path.join(runDir, 'nodes')
  mkdirSync(transcriptDir, { recursive: true })
  mkdirSync(nodesDir, { recursive: true })
  const journalFile = path.join(runDir, 'journal.jsonl')
  const cacheFile = path.join(runDir, 'cache.jsonl')
  const eventsFile = path.join(runDir, 'events.jsonl')
  const liveStatusFile = path.join(runDir, 'live-status.json')
  writeFileSync(journalFile, '', 'utf8')
  writeFileSync(cacheFile, '', 'utf8')
  writeFileSync(eventsFile, '', 'utf8')
  const modelPlanFile = modelPlan.document === null ? null : path.join(runDir, 'model-plan.json')
  if (modelPlanFile) writeFileSync(modelPlanFile, modelPlan.serialized, 'utf8')

  const resumeDir = resolveResumeDir(options.resume_from, stateDir, cwd)
  const resumeRunId = resumeDir ? path.basename(resumeDir) : null
  const runMetadata = {
    runId,
    status: 'running',
    script: scriptFile,
    runnerVersion: RUNNER_VERSION,
    runnerHash,
    scriptHash,
    argsHash,
    cwd,
    sandbox: options.sandbox,
    transcriptDir,
    eventsFile,
    liveStatusFile,
    resumeFromRunId: resumeRunId,
    modelPlan: modelPlanFile,
    modelPlanHash: modelPlan.hash,
    modelPlanSource: modelPlan.source,
    grokBin,
    claudeBin,
    geminiBin,
    startedAt: now(),
  }
  writeJson(path.join(runDir, 'run.json'), runMetadata)

  const context = {
    runId,
    runDir,
    transcriptDir,
    nodesDir,
    journalFile,
    cacheFile,
    eventsFile,
    liveStatusFile,
    cwd,
    cwdHash: hashText(cwd),
    sandbox: options.sandbox,
    sandboxHash: hashText(options.sandbox),
    codexHome,
    codexBin,
    grokBin,
    claudeBin,
    geminiBin,
    runnerVersion: RUNNER_VERSION,
    runnerHash,
    scriptHash,
    argsHash,
    modelPlan: modelPlan.document,
    modelPlanHash: modelPlan.hash,
    lifecycleState,
    requireLifecycle: Boolean(options.require_lifecycle),
    resumeRunId,
    resumeRecords: loadResumeRecords(resumeDir),
  }
  const runtime = createRuntime(context)
  runtime.journal('run_start', {
    runId,
    scriptHash,
    argsHash,
    resumeFromRunId: resumeRunId,
  })
  runtime.startRun({
    runner_version: RUNNER_VERSION,
    runner_hash: runnerHash,
    script_hash: scriptHash,
    args_hash: argsHash,
    model_plan_hash: modelPlan.hash,
    resume_from_run_id: resumeRunId,
  })

  let unhandledAgentCallbackCount = 0
  const captureUnhandledAgentCallback = () => {
    unhandledAgentCallbackCount += 1
  }
  process.on('unhandledRejection', captureUnhandledAgentCallback)
  try {
    let dryCheck
    try {
      dryCheck = await spawnCapture('bash', [CHECK_SCRIPT, scriptFile], {
        cwd,
        env: process.env,
      })
    } catch (error) {
      throw new RunnerError('DRY_CHECK_SPAWN_FAILED', `Could not run check_script.sh: ${error.message}`)
    }
    if (dryCheck.code !== 0) {
      throw new RunnerError('DRY_CHECK_FAILED', 'Workflow dry-check failed', {
        exitCode: dryCheck.code,
        stdout: dryCheck.stdout,
        stderr: dryCheck.stderr,
      })
    }
    runtime.journal('dry_check_passed')

    const executableSource = source.replace(/^export const meta = /m, 'const meta = ')
    const sandboxContext = vm.createContext({
      args: jsonClone(args, 'ARGS_NOT_JSON'),
      agent: runtime.agent,
      parallel: runtime.parallel,
      pipeline: runtime.pipeline,
      phase: runtime.phase,
      log: runtime.log,
    }, { name: `graph-run:${runId}` })
    const workflow = new vm.Script(`(async () => {\n${executableSource}\n})()`, {
      filename: scriptFile,
      displayErrors: true,
    })
    const rawResult = await workflow.runInContext(sandboxContext)
    await runtime.settleAgentCalls()
    if (unhandledAgentCallbackCount) {
      throw new RunnerError(
        'AGENT_CALLBACK_FAILED',
        'An asynchronous agent() Promise callback failed',
        { count: unhandledAgentCallbackCount },
      )
    }
    const result = jsonClone(rawResult)
    runtime.journal('run_end', { status: 'success' })
    runtime.finishRun('success')
    const payload = {
      ok: true,
      runId,
      runDir,
      transcriptDir,
      eventsFile,
      liveStatusFile,
      runnerVersion: RUNNER_VERSION,
      runnerHash,
      result,
      cache: runtime.cache,
    }
    writeJson(path.join(runDir, 'result.json'), payload)
    writeJson(path.join(runDir, 'run.json'), { ...runMetadata, status: 'success', finishedAt: now() })
    return payload
  } catch (error) {
    await runtime.settleAgentCalls({ requireConsumed: false })
    const normalized = error instanceof RunnerError
      ? error
      : new RunnerError('WORKFLOW_FAILED', error.message)
    runtime.journal('run_end', { status: 'failed', code: normalized.code })
    runtime.finishRun('failed', { code: normalized.code })
    const payload = {
      ok: false,
      runId,
      runDir,
      transcriptDir,
      eventsFile,
      liveStatusFile,
      runnerVersion: RUNNER_VERSION,
      runnerHash,
      error: {
        code: normalized.code,
        message: normalized.message,
        ...(normalized.details === undefined ? {} : { details: normalized.details }),
      },
      cache: runtime.cache,
    }
    writeJson(path.join(runDir, 'result.json'), payload)
    writeJson(path.join(runDir, 'run.json'), {
      ...runMetadata,
      status: 'failed',
      errorCode: normalized.code,
      finishedAt: now(),
    })
    throw Object.assign(normalized, { payload })
  } finally {
    process.off('unhandledRejection', captureUnhandledAgentCallback)
  }
}

async function main() {
  try {
    const options = parseCli(process.argv.slice(2))
    if (options.help) {
      process.stdout.write(`${usage()}\n`)
      return
    }
    const payload = await execute(options)
    process.stdout.write(`${JSON.stringify(payload)}\n`)
  } catch (error) {
    const payload = error.payload || {
      ok: false,
      runId: null,
      error: {
        code: error.code || 'RUNNER_FAILED',
        message: error.message,
      },
    }
    process.stdout.write(`${JSON.stringify(payload)}\n`)
    process.exitCode = 1
  }
}

await main()
