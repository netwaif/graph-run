# graph-run 플러그인 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Claude Code에서 `/graph-run <과제>`로 어떤 과제든 그래프(노드·에지·상태)로 설계→승인→실행할 수 있게 하는 마켓플레이스 플러그인을 만든다.

**Architecture:** 플러그인은 스킬 하나(SKILL.md + references + templates + scripts)를 싣는다. 스킬은 문서(판정 축·계약·도구 규칙)로 모델의 설계를 이끌고, 결정적 설치기 `scaffold.py`가 대상 프로젝트에 `.claude/workflows/<task>.js`와 `tasks/<task>/state/run-state.json`을 깐다. 워크플로우 스크립트는 `templates/blocks.js`의 순수 블록 함수를 조립해 작성한다. 도메인 내용은 어디에도 내장하지 않는다.

**Tech Stack:** Python 3.11 (scaffold + unittest 기반 테스트, 외부 의존 없음), Node 22 (`node --check`), bash, Claude Code 플러그인 규격(`.claude-plugin/marketplace.json`, `plugin.json`), Claude Code Workflow 도구.

**Spec:** `docs/superpowers/specs/2026-08-21-graph-run-plugin-design.md`

## Global Constraints

- 하드코딩 금지: 노드 유형·판정 규칙·경로를 고정 목록으로 두지 않는다. 문서는 계약·축·질문만, 값은 설정(`graph-run.config.json`)이 가진다.
- `scaffold.py`는 **기존 파일을 절대 덮어쓰지 않는다**. 덮어쓰기 플래그 없음. 멱등.
- 테스트는 결정적·오프라인(모델 호출 없음). `tests/run.sh` 종료코드 0 = 전부 PASS.
- 모든 문서는 한국어, 코드 식별자는 영문.
- 플러그인 이름 `graph-run`, owner `netwaif`, 버전 `0.1.0`.
- 커밋 메시지 말미에 `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>` 줄을 붙인다.
- 저장소 루트: `~/ai-folder/dev/graph-run` (이미 git init, 스펙 커밋 1개 있음).

---

## File Structure

| 경로 | 책임 |
|---|---|
| `.claude-plugin/marketplace.json` | 마켓플레이스 메타(Claude) |
| `.agents/plugins/marketplace.json` | 마켓플레이스 메타(Codex 호환, loadout과 동일 틀) |
| `plugins/graph-run/.claude-plugin/plugin.json` | 플러그인 메타 |
| `plugins/graph-run/skills/graph-run/SKILL.md` | 스킬 진입점: 0 판정→1 설계→2 승인→3 설치·작성→4 실행→5 보고 |
| `.../references/fit-criteria.md` | 적합성 판정 축·질문·4갈래 출력 형식 |
| `.../references/principles.md` | 노드·에지·상태 계약, 데이터 결정 팬아웃, 금지 |
| `.../references/tool-rules.md` | Workflow 도구 고유 규칙 |
| `.../references/state-contract.md` | run-state 최소 필드·재개 절차 |
| `.../templates/blocks.js` | 조립 블록 순수 함수 6개 |
| `.../templates/workflow.template.js` | meta 리터럴 + 빈 본문 + 블록 사용 예시 |
| `.../templates/run-state.json` | 최소 필드 초기값 |
| `.../templates/checklist.md` | 채점표 섹션 뼈대 |
| `.../scripts/scaffold.py` | 결정적 설치기 |
| `.../scripts/check_script.sh` | `node --check` + meta 리터럴 검증 |
| `plugins/graph-run/examples/README.md` | 예제 등록 규약 |
| `tests/test_scaffold.py`, `tests/test_blocks.mjs`, `tests/run.sh` | 테스트 |
| `README.md`, `LICENSE`, `CHANGELOG.md` | 저장소 문서 |

---

### Task 1: 저장소 뼈대 + 플러그인 메타 + 테스트 러너

**Files:**
- Create: `.claude-plugin/marketplace.json`
- Create: `.agents/plugins/marketplace.json`
- Create: `plugins/graph-run/.claude-plugin/plugin.json`
- Create: `tests/run.sh`
- Create: `tests/test_meta.py`
- Create: `LICENSE` (MIT, Copyright 2026 netwaif), `CHANGELOG.md`, `.gitignore`

**Interfaces:**
- Produces: 플러그인 이름 `graph-run`, 스킬 경로 `plugins/graph-run/skills/graph-run/`. 이후 모든 태스크가 이 경로를 쓴다.

- [ ] **Step 1: 실패 테스트 작성** — `tests/test_meta.py`

```python
import json, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

class TestMeta(unittest.TestCase):
    def test_marketplace_points_to_plugin(self):
        m = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
        self.assertEqual(m["name"], "graph-run")
        p = m["plugins"][0]
        self.assertEqual(p["name"], "graph-run")
        self.assertEqual(p["source"], "./plugins/graph-run")
        self.assertTrue((ROOT / p["source"] / ".claude-plugin/plugin.json").exists())

    def test_plugin_json_fields(self):
        pj = json.loads((ROOT / "plugins/graph-run/.claude-plugin/plugin.json").read_text())
        for k in ("name", "version", "description", "author"):
            self.assertIn(k, pj)
        self.assertEqual(pj["name"], "graph-run")

    def test_agents_marketplace_mirror(self):
        a = json.loads((ROOT / ".agents/plugins/marketplace.json").read_text())
        self.assertEqual(a["plugins"][0]["source"]["path"], "./plugins/graph-run")

if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: 실패 확인** — Run: `python3 tests/test_meta.py` — Expected: FAIL (FileNotFoundError)

- [ ] **Step 3: 메타 파일 작성**

`.claude-plugin/marketplace.json`
```json
{
  "name": "graph-run",
  "description": "그래프 엔지니어링 실행기 — 어떤 과제든 노드(격리 컨텍스트)·에지(코드 분기)·상태(외부 파일)로 설계→승인→실행. 적합성 판정 포함(부적합이면 더 가벼운 방법 권고).",
  "owner": { "name": "netwaif", "email": "netwaif@users.noreply.github.com" },
  "plugins": [
    {
      "name": "graph-run",
      "description": "\"/graph-run <과제>\"로 적합성 판정 → 노드·에지·상태 설계 제시 → 승인 게이트 → Workflow 스크립트 설치·실행. 결정적 설치기(scaffold.py), 조립 블록(blocks.js), run-state 재개 계약 포함.",
      "version": "0.1.0",
      "source": "./plugins/graph-run",
      "author": { "name": "netwaif" }
    }
  ]
}
```

`.agents/plugins/marketplace.json`
```json
{
  "name": "graph-run",
  "interface": { "displayName": "graph-run" },
  "plugins": [
    {
      "name": "graph-run",
      "source": { "source": "local", "path": "./plugins/graph-run" },
      "policy": { "installation": "AVAILABLE", "authentication": "ON_INSTALL" },
      "category": "Coding"
    }
  ]
}
```

`plugins/graph-run/.claude-plugin/plugin.json`
```json
{
  "name": "graph-run",
  "version": "0.1.0",
  "description": "그래프 엔지니어링 실행기. /graph-run <과제> → 적합성 판정 → 노드·에지·상태 설계 → 승인 → Workflow 스크립트 설치·실행·재개. 도메인 무관, 블록 조립형, 결정적 설치기.",
  "author": { "name": "netwaif" }
}
```

`tests/run.sh`
```bash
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
```

`.gitignore`
```
__pycache__/
.DS_Store
```

`CHANGELOG.md`
```markdown
# Changelog

## 0.1.0 — 2026-08-21
- 최초 공개: /graph-run 스킬, 적합성 판정, scaffold.py, blocks.js, run-state 계약.
```

LICENSE는 MIT 전문(Copyright (c) 2026 netwaif).

- [ ] **Step 4: 통과 확인** — Run: `chmod +x tests/run.sh && tests/run.sh` — Expected: `ALL TESTS PASS`

- [ ] **Step 5: Commit**
```bash
git add -A && git commit -m "feat: plugin skeleton, marketplace meta, test runner"
```

---

### Task 2: `scaffold.py` 결정적 설치기

**Files:**
- Create: `plugins/graph-run/skills/graph-run/scripts/scaffold.py`
- Create: `plugins/graph-run/skills/graph-run/templates/run-state.json`
- Create: `plugins/graph-run/skills/graph-run/templates/workflow.template.js` (이 태스크에선 자리만, 내용은 Task 4에서 완성)
- Test: `tests/test_scaffold.py`

**Interfaces:**
- Produces: CLI `python3 scaffold.py --target <dir> --task <name> [--config <json>]`. 종료코드 0. 표준 출력 각 줄 `created <relpath>` 또는 `skipped <relpath>`. 함수 `scaffold(target: Path, task: str, config: dict) -> list[tuple[str, str]]` (action, relpath).
- 설정 키·기본값: `workflows_dir=".claude/workflows"`, `tasks_dir="tasks"`, `state_dir="state"`, `artifacts_dir="artifacts"`, `state_file="run-state.json"`.

- [ ] **Step 1: 실패 테스트 작성** — `tests/test_scaffold.py`

```python
import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "plugins/graph-run/skills/graph-run/scripts/scaffold.py"
sys.path.insert(0, str(SCRIPT.parent))
from scaffold import scaffold, DEFAULTS  # noqa: E402

class TestScaffold(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_fresh_install_creates_layout(self):
        acts = scaffold(self.tmp, "demo", dict(DEFAULTS))
        rel = {r for _, r in acts}
        self.assertIn(".claude/workflows/demo.js", rel)
        self.assertIn("tasks/demo/state/run-state.json", rel)
        self.assertTrue((self.tmp / "tasks/demo/artifacts").is_dir())
        self.assertTrue(all(a == "created" for a, _ in acts))
        st = json.loads((self.tmp / "tasks/demo/state/run-state.json").read_text())
        self.assertEqual(st["task"], "demo")
        for k in ("phase", "gates", "artifacts", "runs"):
            self.assertIn(k, st)
        js = (self.tmp / ".claude/workflows/demo.js").read_text()
        self.assertIn("name: 'demo'", js)

    def test_idempotent_and_never_overwrites(self):
        scaffold(self.tmp, "demo", dict(DEFAULTS))
        target = self.tmp / ".claude/workflows/demo.js"
        target.write_text("USER EDIT")
        acts = scaffold(self.tmp, "demo", dict(DEFAULTS))
        self.assertTrue(all(a == "skipped" for a, _ in acts if _.endswith((".js", ".json"))))
        self.assertEqual(target.read_text(), "USER EDIT")

    def test_config_overrides_paths(self):
        cfg = dict(DEFAULTS, workflows_dir="wf", tasks_dir="jobs")
        acts = scaffold(self.tmp, "x", cfg)
        rel = {r for _, r in acts}
        self.assertIn("wf/x.js", rel)
        self.assertIn("jobs/x/state/run-state.json", rel)

    def test_cli_output_and_exit(self):
        r = subprocess.run([sys.executable, str(SCRIPT), "--target", str(self.tmp), "--task", "cli"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("created .claude/workflows/cli.js", r.stdout)

    def test_cli_config_file(self):
        cfgp = self.tmp / "graph-run.config.json"
        cfgp.write_text(json.dumps({"workflows_dir": "flows"}))
        r = subprocess.run([sys.executable, str(SCRIPT), "--target", str(self.tmp), "--task", "c", "--config", str(cfgp)],
                           capture_output=True, text=True)
        self.assertIn("created flows/c.js", r.stdout)

    def test_rejects_bad_task_name(self):
        with self.assertRaises(ValueError):
            scaffold(self.tmp, "../evil", dict(DEFAULTS))

if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: 실패 확인** — Run: `python3 tests/test_scaffold.py` — Expected: FAIL (ModuleNotFoundError: scaffold)

- [ ] **Step 3: 템플릿 자리 + 설치기 구현**

`templates/run-state.json`
```json
{
  "task": "__TASK__",
  "phase": "designed",
  "gates": {},
  "artifacts": {},
  "runs": []
}
```

`templates/workflow.template.js` (임시 — Task 4에서 완성. `__TASK__` 치환 토큰만 보장)
```js
export const meta = {
  name: '__TASK__',
  description: '__TASK__ 그래프 실행',
  phases: [],
}
// Task 4에서 블록 사용 예시·빈 본문으로 완성
```

`scripts/scaffold.py`
```python
#!/usr/bin/env python3
"""graph-run 결정적 설치기.

대상 프로젝트에 워크플로우 스크립트 자리와 task 상태 폴더를 깐다.
- 기존 파일은 절대 덮어쓰지 않는다(덮어쓰기 플래그 없음). 멱등.
- 경로는 전부 config로 덮어쓸 수 있다. 기본값만 내장.
"""
import argparse, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATES = HERE.parent / "templates"

DEFAULTS = {
    "workflows_dir": ".claude/workflows",
    "tasks_dir": "tasks",
    "state_dir": "state",
    "artifacts_dir": "artifacts",
    "state_file": "run-state.json",
}
_TASK_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


def _render(template_name: str, task: str) -> str:
    return (TEMPLATES / template_name).read_text(encoding="utf-8").replace("__TASK__", task)


def _place(target: Path, rel: str, content: str, acts: list) -> None:
    dst = target / rel
    if dst.exists():
        acts.append(("skipped", rel))
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(content, encoding="utf-8")
    acts.append(("created", rel))


def scaffold(target: Path, task: str, config: dict) -> list:
    if not _TASK_RE.match(task):
        raise ValueError(f"task 이름이 올바르지 않습니다: {task!r} (영숫자·-·_만)")
    cfg = dict(DEFAULTS, **config)
    target = Path(target)
    acts: list = []
    task_root = Path(cfg["tasks_dir"]) / task
    (target / task_root / cfg["artifacts_dir"]).mkdir(parents=True, exist_ok=True)
    _place(target, f"{cfg['workflows_dir']}/{task}.js", _render("workflow.template.js", task), acts)
    _place(target, str(task_root / cfg["state_dir"] / cfg["state_file"]), _render("run-state.json", task), acts)
    return acts


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--target", required=True, help="대상 프로젝트 폴더")
    ap.add_argument("--task", required=True, help="task 이름(워크플로우 이름과 동일)")
    ap.add_argument("--config", help="graph-run.config.json 경로(경로 키 덮어쓰기)")
    a = ap.parse_args(argv)
    config = json.loads(Path(a.config).read_text(encoding="utf-8")) if a.config else {}
    try:
        acts = scaffold(Path(a.target), a.task, config)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    for action, rel in acts:
        print(f"{action} {rel}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: 통과 확인** — Run: `tests/run.sh` — Expected: `ALL TESTS PASS`

- [ ] **Step 5: Commit**
```bash
git add -A && git commit -m "feat: deterministic scaffold.py with config-driven paths"
```

---

### Task 3: `blocks.js` 조립 블록 + `check_script.sh`

**Files:**
- Create: `plugins/graph-run/skills/graph-run/templates/blocks.js`
- Create: `plugins/graph-run/skills/graph-run/scripts/check_script.sh`
- Test: `tests/test_blocks.mjs`, `tests/test_check_script.py`

**Interfaces:**
- Produces (`blocks.js`, ESM export):
  - `verdictSchema(extra = {})` → JSON Schema 객체 `{type:'object', required:['pass','fail_class','notes'], properties:{pass:{type:'boolean'}, fail_class:{type:'string'}, notes:{type:'string'}, ...extra}}`
  - `routeByFailClass(verdict, handlers, fallback)` → `verdict.pass`면 `{routed:'pass'}`; 아니면 `handlers[verdict.fail_class]` 호출 결과, 없으면 `fallback(verdict)` 결과
  - `withRetry(fn, {cap = 2, onFail} = {})` → async; `fn(attempt, lastVerdict)`가 `{pass:true}`면 즉시 반환, cap 소진 시 `{pass:false, fail_class:'retry_exhausted', notes, attempts}`
  - `dedupBy(items, keyFn)` → 첫 등장만 남긴 배열
  - `fanoutByData(items, predicate, mkAgent)` → `{auto:[...], spawned:[...]}` — predicate 참인 건만 `mkAgent(item, i)` 결과(Promise 허용)를 `spawned`에, 나머지는 `auto`
  - `reportDropped(label, before, after, log)` → `before !== after`면 `log(\`${label}: ${before}→${after} (${before-after} 누락)\`)`
- Produces (`check_script.sh <file.js>`): `node --check` 통과 + 파일에 `export const meta = {` 존재 + `meta` 블록 안에 `${`·`(`호출 없음(순수 리터럴) 검사. 실패 시 종료코드 1과 사유 출력.
- Note: Workflow 스크립트는 `import`를 못 쓰므로, SKILL.md(Task 6)는 "필요한 블록을 스크립트에 **복사해 넣는다**"고 안내한다. blocks.js는 정본·테스트 대상이다.

- [ ] **Step 1: 실패 테스트 작성** — `tests/test_blocks.mjs`

```js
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
```

`tests/test_check_script.py`
```python
import subprocess, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
CHK = ROOT / "plugins/graph-run/skills/graph-run/scripts/check_script.sh"

def run(src: str):
    p = Path(tempfile.mkdtemp()) / "wf.js"; p.write_text(src)
    return subprocess.run(["bash", str(CHK), str(p)], capture_output=True, text=True)

class TestCheck(unittest.TestCase):
    def test_ok(self):
        r = run("export const meta = { name: 'a', description: 'b', phases: [] }\nconst x = 1\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
    def test_syntax_error(self):
        self.assertNotEqual(run("export const meta = { name: 'a' \n").returncode, 0)
    def test_missing_meta(self):
        self.assertNotEqual(run("const y = 2\n").returncode, 0)
    def test_meta_not_literal(self):
        r = run("export const meta = { name: `a${1}`, description: f(), phases: [] }\n")
        self.assertNotEqual(r.returncode, 0)

if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: 실패 확인** — Run: `tests/run.sh` — Expected: node test ERR_MODULE_NOT_FOUND, python test FileNotFoundError

- [ ] **Step 3: 구현**

`templates/blocks.js`
```js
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

export function fanoutByData(items, predicate, mkAgent) {
  const auto = []; const spawned = []
  items.forEach((it, i) => { if (predicate(it, i)) spawned.push(mkAgent(it, i)); else auto.push(it) })
  return { auto, spawned }
}

export function reportDropped(label, before, after, log) {
  if (before !== after) log(`${label}: ${before}→${after} (${before - after} 누락)`)
}
```

`scripts/check_script.sh`
```bash
#!/usr/bin/env bash
# Workflow 스크립트 드라이 체크: 구문 + meta 존재 + meta 순수 리터럴.
set -uo pipefail
f="${1:?usage: check_script.sh <file.js>}"
[ -f "$f" ] || { echo "FAIL: no such file $f"; exit 1; }
if ! node --check "$f" 2>/tmp/graph-run-check.err; then
  echo "FAIL: syntax"; cat /tmp/graph-run-check.err; exit 1
fi
grep -q '^export const meta = {' "$f" || { echo "FAIL: 'export const meta = {' 없음"; exit 1; }
# meta 블록 = 첫 'export const meta' 줄부터 첫 '^}' 줄까지
meta=$(awk '/^export const meta = \{/{p=1} p{print} p&&/^\}/{exit}' "$f")
if echo "$meta" | grep -Eq '\$\{|[A-Za-z_][A-Za-z0-9_]*\(' ; then
  echo "FAIL: meta는 순수 리터럴이어야 합니다(템플릿 보간·함수 호출 금지)"; exit 1
fi
echo "OK: $f"
```

- [ ] **Step 4: 통과 확인** — Run: `chmod +x plugins/graph-run/skills/graph-run/scripts/check_script.sh && tests/run.sh` — Expected: `blocks ok` + `ALL TESTS PASS`

- [ ] **Step 5: Commit**
```bash
git add -A && git commit -m "feat: blocks.js composable helpers and check_script.sh dry check"
```

---

### Task 4: `workflow.template.js` 완성 + `checklist.md`

**Files:**
- Modify: `plugins/graph-run/skills/graph-run/templates/workflow.template.js`
- Create: `plugins/graph-run/skills/graph-run/templates/checklist.md`
- Test: `tests/test_template.py`

**Interfaces:**
- Consumes: `scaffold()`의 `__TASK__` 치환, `check_script.sh`.
- Produces: 설치 직후 스크립트가 드라이 체크를 통과한다(빈 본문이지만 유효). 블록 6개가 본문에 복사돼 있다.

- [ ] **Step 1: 실패 테스트 작성** — `tests/test_template.py`

```python
import subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SK = ROOT / "plugins/graph-run/skills/graph-run"
sys.path.insert(0, str(SK / "scripts"))
from scaffold import scaffold, DEFAULTS  # noqa: E402

class TestTemplate(unittest.TestCase):
    def test_scaffolded_script_passes_dry_check(self):
        tmp = Path(tempfile.mkdtemp())
        scaffold(tmp, "t1", dict(DEFAULTS))
        r = subprocess.run(["bash", str(SK / "scripts/check_script.sh"), str(tmp / ".claude/workflows/t1.js")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_template_carries_all_blocks(self):
        src = (SK / "templates/workflow.template.js").read_text()
        for fn in ("verdictSchema", "routeByFailClass", "withRetry", "dedupBy", "fanoutByData", "reportDropped"):
            self.assertIn(f"function {fn}", src)
        self.assertNotIn("import ", src)

    def test_checklist_has_section_skeleton(self):
        md = (SK / "templates/checklist.md").read_text()
        for h in ("## 산출물", "## 판정 출력", "## fail_class"):
            self.assertIn(h, md)

if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: 실패 확인** — Run: `python3 tests/test_template.py` — Expected: FAIL (blocks 없음, checklist 없음)

- [ ] **Step 3: 템플릿 완성**

`templates/workflow.template.js`
```js
// graph-run 워크플로우 템플릿 — 도메인 내용 없음. 설계 제시·승인 후 본문을 채운다.
// 규칙: meta는 순수 리터럴 / Date.now()·Math.random()·new Date() 금지 / import 금지(블록은 아래 복사본 사용)
export const meta = {
  name: '__TASK__',
  description: '__TASK__ 그래프 실행',
  phases: [],
}

// ── 블록(정본: templates/blocks.js — 수정 시 정본·테스트 먼저) ─────────────
function verdictSchema(extra = {}) {
  return { type: 'object', required: ['pass', 'fail_class', 'notes'],
    properties: { pass: { type: 'boolean' }, fail_class: { type: 'string' }, notes: { type: 'string' }, ...extra } }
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
//   const { auto, spawned } = fanoutByData(items, x => x.needsJudgment, (x) => agent(`...${x.text}`, { schema: VERDICT, phase: 'Make' }))
//   const results = await parallel(spawned.map(p => () => p))
//   for (const v of results.filter(Boolean)) routeByFailClass(v, { style: () => log('style fix'), facts: () => log('facts fix') }, v => log('unhandled ' + v.fail_class))
const results = []
return { results, note: '본문을 설계대로 채우세요' }
```

`templates/checklist.md`
```markdown
# 채점표 — __TASK__

> 검수 노드는 메이커의 로그·사고 과정을 받지 않는다. 이 파일 + 산출물 + facts만 본다.

## 산출물
<!-- 산출물마다 하나. 형식: ### <이름> → 기준 목록(체크박스). 기계 체크 가능한 항목은 (코드) 표기 -->

## 판정 출력
검수 노드는 `verdictSchema()` 형식으로 답한다: `pass`(bool) · `fail_class`(아래 표 중 하나) · `notes`(근거).

## fail_class
<!-- 원인별 갈 길이 다르다. 형식: | fail_class | 뜻 | 라우팅(코드) | -->
| fail_class | 뜻 | 라우팅 |
|---|---|---|
| retry_exhausted | 재시도 캡 소진 | 사람에게 보고 |
```

- [ ] **Step 4: 통과 확인** — Run: `tests/run.sh` — Expected: `ALL TESTS PASS`

- [ ] **Step 5: Commit**
```bash
git add -A && git commit -m "feat: workflow template with inlined blocks, checklist skeleton"
```

---

### Task 5: references 4종 (판정 축·원칙·도구 규칙·상태 계약)

**Files:**
- Create: `plugins/graph-run/skills/graph-run/references/fit-criteria.md`
- Create: `plugins/graph-run/skills/graph-run/references/principles.md`
- Create: `plugins/graph-run/skills/graph-run/references/tool-rules.md`
- Create: `plugins/graph-run/skills/graph-run/references/state-contract.md`
- Test: `tests/test_references.py`

**Interfaces:**
- Produces: SKILL.md(Task 6)가 단계마다 읽을 파일. 고정 목록·임계값·키워드 규칙 없음.

- [ ] **Step 1: 실패 테스트 작성** — `tests/test_references.py`

```python
import re, unittest
from pathlib import Path
REF = Path(__file__).resolve().parents[1] / "plugins/graph-run/skills/graph-run/references"

class TestRefs(unittest.TestCase):
    def test_files_exist(self):
        for n in ("fit-criteria.md", "principles.md", "tool-rules.md", "state-contract.md"):
            self.assertTrue((REF / n).exists(), n)

    def test_fit_criteria_has_axes_and_four_outcomes(self):
        md = (REF / "fit-criteria.md").read_text()
        self.assertGreaterEqual(len(re.findall(r"^### 축", md, re.M)), 4)
        for o in ("일반 세션", "루프", "서브에이전트", "그래프 진행"):
            self.assertIn(o, md)
        self.assertNotRegex(md, r"점수|임계|threshold|정규식")

    def test_state_contract_min_fields(self):
        md = (REF / "state-contract.md").read_text()
        for k in ("task", "phase", "gates", "artifacts", "runs", "resumeFromRunId"):
            self.assertIn(k, md)

    def test_tool_rules_mentions_hard_constraints(self):
        md = (REF / "tool-rules.md").read_text()
        for k in ("Date.now", "resumeFromRunId", "순수 리터럴", "null"):
            self.assertIn(k, md)

if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: 실패 확인** — Run: `python3 tests/test_references.py` — Expected: FAIL

- [ ] **Step 3: 문서 작성**

`references/fit-criteria.md`
```markdown
# 적합성 판정 — 축과 질문

이 문서는 규칙 엔진이 아니다. 키워드·점수·임계값으로 판정하지 않는다. 아래 축마다 질문을 과제에 대조해 **모델이** 판단하고, 근거를 항목별로 적는다. 축 추가 = `### 축` 항목 추가.

## 판정의 단일 기준
**흐름 결정이 데이터에 따라 갈리는가.** 입력을 보기 전엔 노드 수·경로를 말할 수 없고, 실패 원인마다 갈 길이 다르고, 중단 뒤 그 지점에서 재개해야 한다면 그래프다. 그렇지 않으면 더 가벼운 방법이 정답이다.

### 축 1 — 분기
- 질문: 입력 내용에 따라 다음에 할 일이 달라지는가? 판단이 필요한 건과 필요 없는 건이 섞여 있는가?
- 있음 신호: "걸린 것만", "충돌하는 것만", "종류별로 다르게"
- 없음 신호: 모든 항목이 같은 처리를 받는다

### 축 2 — 실패 경로
- 질문: 검수가 FAIL일 때 원인에 따라 다른 조치가 필요한가(수정 재시도 / 입력 보강 / 사람 보고)?
- 없음 신호: 실패하면 그냥 다시 해 보면 된다

### 축 3 — 격리
- 질문: 작업 단위를 서로 모르게 해야 품질이 오르는가(검수자가 메이커의 사고 과정을 보면 안 되는가, 항목끼리 오염되면 안 되는가)?
- 없음 신호: 한 컨텍스트에서 이어 하는 게 오히려 낫다

### 축 4 — 재개
- 질문: 중간에 끊기면 처음부터 다시 하는 비용이 큰가? 어디까지 됐는지를 파일로 남겨야 하는가?
- 없음 신호: 몇 분이면 다시 한다

### 축 5 — 합류
- 질문: 여러 결과를 모아 교차 검수하거나 병합해야 하는 지점이 있는가?
- 없음 신호: 결과를 모을 필요가 없다(각자 끝나면 끝)

## 네 갈래 출력
판정은 아래 중 하나로 끝나며, 어느 경우든 **축별 근거를 표로 적는다**(블랙박스 거절 금지).

| 판정 | 언제 | 스킬의 행동 |
|---|---|---|
| **일반 세션 권고** | 축 대부분 없음. 단일 작업 | 이유 한 줄 + 바로 그 작업을 하라고 안내. 설치 없음 |
| **루프 권고** | 같은 일의 초안→검수→수정 반복뿐, 분기·합류 없음 | "노드 하나짜리 그래프는 루프와 같다" + 루프 방법 안내. 설치 없음 |
| **서브에이전트 팬아웃 권고** | 독립 작업 N개, 서로 모름, 합류·실패 경로 없음 | `Agent` 병렬 안내. 설치 없음 |
| **그래프 진행** | 분기·실패 경로·합류 중 둘 이상 + 재개 또는 격리 | 설계 제시 단계로 |

경계(요소 일부만)면 빠진 축을 말하고 `AskUserQuestion`으로 "그래도 그래프 / 가벼운 방법" 선택을 받는다.
```

`references/principles.md`
```markdown
# 그래프 원칙 — 3요소 계약

**판단은 모델에, 신뢰성은 코드에.** 내용 판단만 LLM 노드가 하고, 흐름·검증·재시도·기록은 코드가 한다.

## 노드 계약
- 격리 입력: 노드는 자기 일에 필요한 입력만 받는다. 검수 노드는 메이커의 로그·사고 과정을 받지 않는다(산출물 + 채점표 + facts만).
- 구조화 출력: `schema`로 받는다. 검수 노드 출력은 `verdictSchema()` 기반 — `pass`·`fail_class`·`notes` 필수.
- 모델 분리: 가능하면 메이커와 검수에 다른 모델을 쓴다(같은 결함 컨텍스트 공유 차단).
- 노드 내부는 루프일 수 있다(생성→검수→수정 소루프). 루프는 그래프의 칸 하나 안에 포갠다.
- 노드 유형 고정 목록은 없다. 과제가 요구하는 노드를 설계한다.

## 에지 계약
- 흐름 결정은 스크립트 코드(`if`/`catch`/`pipeline`)가 한다. LLM 서술이 아니다.
- classify/router 에이전트 노드를 만들지 않는다 — 원인(`fail_class`)은 검수 출력에 이미 있고, 그걸 읽어 가르는 건 `routeByFailClass` 코드다(조정 토큰 0).
- 무조건 재시도 금지. `fail_class`별로 경로를 가른다(수정 재시도 / 입력 보강 / 사람 보고). 재시도는 `withRetry` 캡.
- 배리어(`parallel` 후 전체 대기)는 전체 결과가 필요할 때만(dedup·교차 검수·0건 조기 종료). 그 외는 `pipeline`.

## 상태 계약
- 상태는 컨텍스트 밖 파일 — `run-state.json`(워크플로우 밖 사실) + `journal.jsonl`(워크플로우 안 사실). 상세는 `state-contract.md`.
- 사람 게이트는 그래프 밖. Workflow 호출 전후 메인 세션에서 `AskUserQuestion`으로 받고 결과를 run-state `gates`에 적는다.

## 데이터 결정 팬아웃
- 노드 수는 고정이 아니다. 코드가 입력을 보고 노드를 찍어낸다(`fanoutByData`). 판단 불필요 건은 LLM을 거치지 않고 코드가 통과시킨다.
- 누락·축소가 있으면 `reportDropped`로 `log()`한다. 조용한 절삭 금지.

## 기계 체크는 코드로
존재·개수·grep 중복·금지 문자열 대조·스키마/XML 검증은 bash/JS. LLM 노드로 만들지 않는다.

## 금지
- 노드 하나짜리 그래프(= 루프). 적합성 판정에서 걸러라.
- 메이커 로그를 검수에 전달.
- 하드코딩된 도메인 노드 목록을 템플릿에 넣기.
```

`references/tool-rules.md`
```markdown
# Workflow 도구 고유 규칙 (어기면 실행 전에 깨진다)

- `export const meta = { name, description, phases }`는 **순수 리터럴**. 변수·함수 호출·템플릿 보간 금지. `check_script.sh`가 검사.
- 스크립트 안에서 `Date.now()`·`Math.random()`·무인자 `new Date()`는 throw된다(재개 보호). 타임스탬프는 `args`로 넣거나 반환 뒤 바깥에서 찍는다.
- `import`/`require` 불가. 블록은 스크립트 본문에 복사(템플릿에 이미 복사돼 있음).
- `agent()`는 사용자가 스킵하거나 API 오류면 `null`을 반환한다 — `.filter(Boolean)` 필수. `parallel()`의 thunk가 throw하면 그 자리가 `null`.
- `schema` 옵션으로 구조화 출력을 강제한다. 검수 노드는 `verdictSchema()` 기반.
- 규모: 기본 guideline medium(에이전트 15개 미만). 큰 과제는 Workflow를 단계별로 나눠 호출한다(한 Workflow에 합치지 않는다).
- `pipeline()`이 기본. `parallel()` 배리어는 전체 결과가 필요할 때만.
- 반환값·`runId`·`transcriptDir`는 호출 직후 run-state에 기록한다. `journal.jsonl`이 노드별 결과의 정본.
- 재개는 `Workflow({scriptPath, resumeFromRunId})`. 같은 스크립트+args면 캐시 100% 히트.
- `phase` 옵션으로 진행 그룹을 명시한다(`pipeline` 안에서 전역 `phase()`는 경합).
- 누락·절삭은 `log()`로 보고한다.
```

`references/state-contract.md`
```markdown
# run-state 계약 + 재개 절차

경로(기본): `tasks/<task>/state/run-state.json` — `scaffold.py`가 초기화. 경로는 `graph-run.config.json`으로 바꿀 수 있다.

## 최소 필드 (그 외 자유 확장)
```json
{
  "task": "<task>",
  "phase": "designed | scaffolded | running | done | blocked",
  "gates": { "<게이트명>": { "approved": true, "by": "user", "note": "" } },
  "artifacts": { "<이름>": "<경로>" },
  "runs": [ { "runId": "wf_...", "transcriptDir": "...", "summary": "...", "returned": {} } ]
}
```

## 원칙
- **워크플로우 밖 사실만** 담는다: 사람 게이트 승인, 확정 입력의 해시, 산출물 경로, phase.
- 워크플로우 안 사실(노드별 시도·판정)은 `journal.jsonl`이 정본. run-state에는 **반환된 뒤** 요약만 적는다.
- Workflow 반환 즉시 `runs[]`에 추가하고, `<transcriptDir>/journal.jsonl`·`agent-*.jsonl`을 `tasks/<task>/state/run-records/<runId>/`로 복사한다.

## 재개 절차
1. run-state를 읽는다. `phase`가 `running`/`blocked`면 마지막 `runs[-1].runId`를 취한다.
2. `Workflow({ scriptPath: '.claude/workflows/<task>.js', resumeFromRunId: '<runId>' })`.
3. 반환 후 `runs[]`에 새 항목 추가, `phase` 갱신.
```

- [ ] **Step 4: 통과 확인** — Run: `tests/run.sh` — Expected: `ALL TESTS PASS`

- [ ] **Step 5: Commit**
```bash
git add -A && git commit -m "docs: references — fit criteria, principles, tool rules, state contract"
```

---

### Task 6: `SKILL.md` + `examples/README.md`

**Files:**
- Create: `plugins/graph-run/skills/graph-run/SKILL.md`
- Create: `plugins/graph-run/examples/README.md`
- Test: `tests/test_skill_md.py`

**Interfaces:**
- Consumes: Task 2~5 전부.
- Produces: `/graph-run` 트리거 스킬.

- [ ] **Step 1: 실패 테스트 작성** — `tests/test_skill_md.py`

```python
import re, unittest
from pathlib import Path
SK = Path(__file__).resolve().parents[1] / "plugins/graph-run/skills/graph-run"

class TestSkill(unittest.TestCase):
    def test_frontmatter(self):
        md = (SK / "SKILL.md").read_text()
        self.assertTrue(md.startswith("---\nname: graph-run\n"))
        self.assertRegex(md, r"^description: .+graph-run.+", re.M)

    def test_steps_and_references_linked(self):
        md = (SK / "SKILL.md").read_text()
        for s in ("0. 적합성 판정", "1. 설계 제시", "2. 승인 게이트", "3. 설치·작성", "4. 실행", "5. 보고"):
            self.assertIn(s, md)
        for r in ("references/fit-criteria.md", "references/principles.md", "references/tool-rules.md",
                  "references/state-contract.md", "scripts/scaffold.py", "scripts/check_script.sh", "templates/checklist.md"):
            self.assertIn(r, md)
        self.assertIn("examples/*/README.md", md)

    def test_examples_readme(self):
        md = (SK.parents[1] / "examples/README.md").read_text()
        self.assertIn("README.md", md)

if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: 실패 확인** — Run: `python3 tests/test_skill_md.py` — Expected: FAIL

- [ ] **Step 3: 작성**

`SKILL.md`
```markdown
---
name: graph-run
description: Use when the user wants to run a task as a graph (isolated-context nodes, code-decided edges, externalized state) in Claude Code, or asks whether a task fits graph engineering. Triggers on "/graph-run <과제>", "그래프로 돌려줘", "그래프 엔지니어링으로 해줘", "이 작업 그래프에 맞아?", "워크플로우 그래프 설계해줘", "노드로 쪼개서 실행". Starts with a fit check (recommends a lighter method — plain session / loop / subagent fan-out — when the task does not branch on data), then design → approval gate → scaffold → Workflow run → resumable state.
---

# graph-run — 그래프 엔지니어링 실행기

어떤 과제든 **노드(격리 컨텍스트)·에지(코드 분기)·상태(외부 파일)**로 설계해 실행한다. 도메인 내용은 이 스킬에 없다 — 과제마다 설계한다. 원칙: **판단은 모델에, 신뢰성은 코드에.**

절차는 6단계이며 순서를 건너뛰지 않는다. 각 단계에서 지정된 참조 파일을 **읽고** 진행한다.

## 0. 적합성 판정 — `references/fit-criteria.md`
과제를 축별 질문에 대조해 네 갈래 중 하나로 판정한다: 일반 세션 권고 / 루프 권고 / 서브에이전트 팬아웃 권고 / 그래프 진행. **근거를 축별 표로 보여준다.** 부적합이면 더 가벼운 방법을 구체적으로 안내하고 **여기서 끝낸다**(설치하지 않는다). 경계면 `AskUserQuestion`으로 선택을 받는다.

## 1. 설계 제시 — `references/principles.md`
대상 폴더를 탐색한 뒤 아래를 표로 제시한다:
- 노드 표: 이름 · 입력(격리 범위) · 출력 schema · 모델 · 격리 이유
- 에지: 코드 분기 목록 · `fail_class` 목록과 각 경로 · 배리어가 있다면 왜 필요한지
- 데이터 결정 팬아웃 지점: 무엇이 노드 수를 정하는지, 판단 불필요 건은 어떻게 코드가 통과시키는지
- 상태: run-state 필드 · 사람 게이트 목록(그래프 밖) · 기계 체크 목록(bash)
- 규모 추정(에이전트 수). 15개를 넘으면 Workflow를 나눈다.
설계 제시는 간결하게 — 표와 한 줄 설명. 장황한 서술 금지.

## 2. 승인 게이트
`AskUserQuestion`으로 승인을 받는다. 수정 요청이면 1로 돌아간다. **승인 전에 파일을 만들지 않는다.**

## 3. 설치·작성 — `references/tool-rules.md`, `references/state-contract.md`
1. `python3 <이 스킬 폴더>/scripts/scaffold.py --target <폴더> --task <이름> [--config graph-run.config.json]` — 출력의 created/skipped를 사용자에게 보여준다. 기존 파일은 덮어쓰지 않는다.
2. `.claude/workflows/<이름>.js`의 본문을 설계대로 채운다. 블록(`verdictSchema`·`routeByFailClass`·`withRetry`·`dedupBy`·`fanoutByData`·`reportDropped`)은 템플릿에 이미 복사돼 있다. `import` 금지.
3. 채점표가 필요하면 `templates/checklist.md`를 `tasks/<이름>/checklist.md`로 복사해 채운다.
4. `bash <이 스킬 폴더>/scripts/check_script.sh .claude/workflows/<이름>.js` — 통과 전 실행 금지.
5. run-state `phase`를 `scaffolded`로, 승인 게이트를 `gates`에 기록.

## 4. 실행
`Workflow({ scriptPath: '.claude/workflows/<이름>.js', args: {...} })`. 반환 **즉시** `runs[]`에 runId·transcriptDir·summary를 기록하고 `journal.jsonl`·`agent-*.jsonl`을 `tasks/<이름>/state/run-records/<runId>/`로 복사한다. `phase`를 `done` 또는 `blocked`로.
중단·오류 시 재개: `references/state-contract.md`의 재개 절차(`resumeFromRunId`).

## 5. 보고
간결하게: 결과 요약 · **코드로 처리한 조정 목록**(재시도·분기·dedup·누락 보고) · 사람 보고로 빠진 `fail_class` 건 · 재개 방법 한 줄.

## 예제
`examples/*/README.md`를 나열해 참고본으로 제시한다(고정 목록 없음 — 폴더 추가가 곧 등록).

## 하지 말 것
- 적합성 판정 없이 설치 · 승인 없이 파일 생성 · 드라이 체크 없이 실행
- classify/router 에이전트 노드 · 메이커 로그를 검수에 전달 · 무조건 재시도
- 템플릿에 도메인 노드 목록 하드코딩
```

`examples/README.md`
```markdown
# 예제 등록 규약

`examples/<이름>/` 폴더 하나가 예제 하나다. 필수 파일은 `README.md` 하나 — 첫 줄 `# <제목>`, 이어서 과제 한 줄 요약·적합성 판정 결과·노드/에지/상태 요약·실행 기록 수치. 스크립트(`<이름>.js`)·채점표·run-state 사본을 같이 두면 좋다.

SKILL.md는 `examples/*/README.md`를 동적으로 나열한다. 고정 목록에 추가할 필요 없다.
```

- [ ] **Step 4: 통과 확인** — Run: `tests/run.sh` — Expected: `ALL TESTS PASS`

- [ ] **Step 5: Commit**
```bash
git add -A && git commit -m "feat: SKILL.md 6-step procedure with fit check; examples convention"
```

---

### Task 7: README + 로컬 설치 + 스모크 실행

**Files:**
- Create: `README.md`
- Modify: `CHANGELOG.md` (스모크 결과 반영 시)

**Interfaces:**
- Consumes: 전체.
- Produces: 로컬 마켓플레이스로 설치된 `graph-run@graph-run` 플러그인, 스모크 통과 기록.

- [ ] **Step 1: README 작성**

```markdown
# graph-run

Claude Code용 그래프 엔지니어링 실행기. `/graph-run <과제>` 한 줄로 **적합성 판정 → 노드·에지·상태 설계 → 승인 → Workflow 실행·재개**.

## 설치
```
/plugin marketplace add netwaif/graph-run
/plugin install graph-run@graph-run
```

## 사용
```
/graph-run 유튜브 영상 한 편 준비물 6종 만들기
```
과제가 그래프에 맞지 않으면(데이터에 따라 흐름이 갈리지 않으면) 더 가벼운 방법을 권고하고 끝난다.

## 무엇이 들어 있나
- `skills/graph-run/SKILL.md` — 6단계 절차
- `references/` — 판정 축 · 3요소 계약 · Workflow 도구 규칙 · run-state 계약
- `templates/` — 조립 블록(`blocks.js`) · 워크플로우 템플릿 · run-state · 채점표 뼈대
- `scripts/scaffold.py` — 결정적 설치기(기존 파일 보존, 경로 설정 가능)
- `examples/` — 폴더 추가 = 예제 등록

## 테스트
`tests/run.sh` — 결정적·오프라인.

## 라이선스
MIT
```

- [ ] **Step 2: 로컬 마켓플레이스로 설치·확인**

Run (이 세션의 사용자가 직접): `/plugin marketplace add ~/ai-folder/dev/graph-run` → `/plugin install graph-run@graph-run` → 새 세션에서 스킬 목록에 `graph-run:graph-run` 표시 확인.
기록: 표시되면 CHANGELOG에 "로컬 설치 확인 2026-08-21" 한 줄.

- [ ] **Step 3: 스모크 — 부적합 과제**

새 임시 폴더에서 `/graph-run README 오타 고쳐줘`. Expected: 축별 근거 표 + "일반 세션 권고" + 설치 없음(폴더에 파일 생성 0).

- [ ] **Step 4: 스모크 — 적합 과제**

같은 임시 폴더에서 `/graph-run 문장 5개를 각각 검수해 문체·사실 오류를 fail_class로 가르고, 문체 오류만 1회 수정 재시도` 를 args `{items:[...5문장]}`로. Expected: 설계 제시 → 승인 → `.claude/workflows/<task>.js` + `tasks/<task>/state/run-state.json` 생성 → 드라이 체크 OK → Workflow 실행(에이전트 ≤ 8) → run-state `runs[0].runId` 기록 → 보고에 "코드로 처리한 조정 목록".

- [ ] **Step 5: 스모크에서 드러난 결함 수정 + Commit**

드러난 블록 부족·문서 누락은 해당 태스크의 테스트부터 추가해 고친다.
```bash
git add -A && git commit -m "docs: README, smoke-tested local install"
```

---

## Self-Review

- **Spec coverage**: 저장소 구조(T1·T6), 6단계 흐름(T6), fit-criteria 축·4갈래·규칙엔진 아님(T5 + 테스트로 `점수|임계|정규식` 금지), principles/tool-rules/state-contract(T5), blocks 6개(T3), 템플릿 빈 본문·도메인 없음(T4), scaffold 설정·멱등·덮어쓰기 없음(T2), examples 동적 등록(T6), 오류 처리(부적합→정상 종료 T6·드라이 체크 실패→실행 금지 T6·scaffold 충돌→skipped T2), 테스트(T1~T6 + 스모크 T7). 후속(타워 SESSION.md 등)은 저장소 밖 — 본 계획 범위 아님. 갭 없음.
- **Placeholder**: 없음. T2의 임시 템플릿은 T4에서 완성되며 두 곳 모두 실제 내용을 적었다.
- **Type consistency**: `scaffold(target, task, config) -> list[(action, rel)]`, `DEFAULTS` 키 5개, 블록 함수명 6개가 T3·T4·T5·T6에서 동일. `check_script.sh <file>` 종료코드 규약 동일. run-state 필드 5개(task·phase·gates·artifacts·runs) T2·T5 동일.
