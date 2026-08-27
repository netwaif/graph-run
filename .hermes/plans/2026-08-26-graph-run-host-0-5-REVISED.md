# graph-run 호스트 0~5 닫기 — 설계 REVISED (구멍 1~6 반영)

> 선행본: `.hermes/plans/2026-08-26_190041-graph-run-host-0-5.md`
> SHA `9f3cb60af0ac159ba6893d06b91d1e304f8ae2bd573e23c000c7026f1235b65e` — **REJECT**. 바이트 불변으로 남긴다.
> 기각 근거: `.../tasks/20260826-graph-run-host-05-design-review/result.md`
> SHA `f655b45b2bc159cf0a457cc0587d41e1edf6394f0b823801909fe4d477d4bce2`
> 이 문서가 구현 정본이다. 선행본과 충돌하면 이 문서를 따른다.
> 정본 계보: `docs/superpowers/specs/2026-08-21-graph-run-plugin-design.md` (플러그인 0~5).

**Goal:** 지시 채팅에 5축·노드 표가 올라가고, 승인이 **기계 조건**이 되며, 승인된 그 표(SHA)로만 워크플로우 파일이 생기고 실행된다.

**Architecture:** 런 1(HOST) = FIT + DESIGN, 항상 OWNER에서 정지. 사이에 사람. 런 2(DOMAIN) = 컴파일된 `.claude/workflows/<task>.js`를 같은 `codex_runner.mjs`가 실행. 컴파일러는 결정적 Python이며 도메인 문장을 발명하지 않는다.

여행 도메인 노드 하드코딩, Claude `/workflows` 위젯 픽셀 복제는 비목표다.

---

## 선행본에서 바뀐 것 (구멍 1~6)

| # | 채택된 구멍 | 선행본 | 이 설계 |
|---|---|---|---|
| 1 | 부적합 FIT도 DESIGN/OWNER로 감 | `verdict: {type:'string'}` 자유 문자열 | `verdict` **enum 4갈래**. 열거 밖 = `STRUCTURED_OUTPUT_SCHEMA_MISMATCH`. `graph`가 아니면 DESIGN `agent()` **0회**로 종료 |
| 2 | OWNER가 compile/run2의 기계 조건 아님 | 사람 승인 = 산문 | compile은 `--approval` 영수증 없이는 exit 2. compile이 `lifecycle-state.json`에 `OWNER_GATE=PASS + receipt_sha256`를 쓰고, 런 2는 `--require-lifecycle`로 그것을 강제 |
| 3 | scaffold가 빈 `.js`를 깔면 compile이 영원히 skip | "파일 있으면 skip" | **빈 템플릿 본문(바이트 동일)일 때만 채운다**. 사람이 고친 파일은 skip + exit 2 |
| 4 | 승인 표와 compile 입력이 SHA로 안 묶임 | 표는 `result.json` 렌더 | `chat_tables.py`가 표와 함께 `design_sha256`을 찍는다. 승인 영수증이 그 SHA를 담고, compile이 실제 design 바이트의 canonical SHA와 재대조 |
| 5 | fanout 기본이 전부 spawn, `nodes[i]` 인덱스 | `x.needsJudgment !== false` | `x.needsJudgment === true`인 건만 spawn(명시 opt-in). 아이템 인덱스로 노드를 고르지 않는다 — fanout 노드 **자기 스펙**을 모든 아이템에 쓴다 |
| 6 | 모르는 `fail_class`는 log 후 성공 | fallback = `log` | fallback이 `unhandled`에 모으고, 하나라도 있으면 스크립트가 `{ ok: false, fail_closed: 'UNHANDLED_FAIL_CLASS' }`를 낸다. 빈 `fail_class` 에지는 compile exit 2 |

기각: Grok "`--require-lifecycle` 없음" — `codex_runner.mjs` HEAD에 있다(`OWNER_GATE_NOT_PASSED`).
한정: `host-lifecycle.js` / `vendor_tier.py`는 커밋 HEAD에 없고 워킹트리 미추적. clone 관점의 지적은 사실이다.

선행본에서 **철회**한 것: "compile이 model-plan을 같이 쓴다". model-plan은 router 실행 + bounded replay 계약이라 컴파일러가 위조할 수 없다. 대신 compile은 `compile-receipt.json`(노드별 producer/verifier 모델·effort·근거 + design SHA)을 쓴다. 런 2는 `.js`에 인라인된 `model`/`effort`로 돈다.

---

## 런 1 — `templates/host-lifecycle.js`

```text
FIT     producer + verifier (+1 retry)   phase 'FIT'
  verdict ∈ {session, loop, subagent, graph}   ← 스키마 enum
  axes[] 정확히 5개                             ← JS 검사
  verdict !== 'graph'  → return { stop: 'not-graph', fit, ... }   (DESIGN 호출 0)
  axes.length !== 5    → return { stop: 'fit-axes-missing', ... } (DESIGN 호출 0)
DESIGN  producer + verifier (+1 retry)   phase 'DESIGN'
  항상 → return { waiting: 'OWNER_GATE', fit, fit_verifier, design, design_verifier }
```

- 호스트는 `args.owner_approved`를 **읽지 않는다**. 분기 삭제.
- SCAFFOLD / EXECUTE 스텁 `agent()` **삭제**. `meta.phases = ['FIT','DESIGN','OWNER_GATE']`.
- `host-routing-spec.json`에서 `scaffold`·`scaffold_verifier`·`execute`·`execute_verifier` 노드 삭제.
- 도메인 성공의 정본은 런 2 runner 결과다. 호스트가 `ok: true`를 지어내지 않는다.

FIT 스키마:

```js
{
  type: 'object', additionalProperties: false,
  properties: {
    verdict: { type: 'string', enum: ['session', 'loop', 'subagent', 'graph'] },
    recommendation: { type: 'string' },
    axes: { type: 'array', items: { type: 'object', additionalProperties: false,
      properties: { name: {type:'string'}, question: {type:'string'}, signal: {type:'string'}, leans: {type:'string'} },
      required: ['name','question','signal','leans'] } },
  },
  required: ['verdict', 'recommendation', 'axes'],
}
```

DESIGN 스키마는 선행본 유지(`nodes[]` name·input·schema·model·isolation·count_source / `edges[]` fail_class·route).

호스트 테스트: OWNER 전 호출 수 = 4. 부적합이면 2. `owner_approved: true`여도 4 + `waiting`.

---

## 사람 게이트 — 표와 승인 영수증

`scripts/chat_tables.py --result <runDir>/result.json [--out chat-tables.md]`

- 입력 정본은 호스트 런의 `result.json`. 별도 overlay 없음.
- 출력: FIT 축 표(`fit.axes` 그대로) + 노드 표(`design.nodes` 그대로) + 에지 표(`design.edges` 그대로) + 마지막 줄 `design_sha256: <64hex>`.
- SHA = `design` 객체의 canonical JSON(`sort_keys=True, separators=(',',':'), ensure_ascii=False`) UTF-8 바이트의 SHA-256.
- 산문 꾸미기 금지. 컬럼 값은 JSON 문자열 그대로(파이프만 이스케이프).

사람이 그 표를 보고 승인하면 바깥(Hermes clarify / Claude `AskUserQuestion`)이 승인 영수증을 쓴다:

```json
{ "task": "<name>", "design_sha256": "<표에 찍힌 그 값>", "owner_approved": true, "approved_by": "<who>", "approved_at": "<ISO8601>" }
```

승인 후 모델을 바꾸면 design 바이트가 바뀌고 SHA가 어긋나 compile이 거부한다. 이것이 구멍 4의 기계 잠금이다.

---

## 컴파일 — `scripts/compile_workflow.py`

```text
python3 compile_workflow.py --design <design.json> --approval <approval.json> \
        --task <name> --target <dir> [--output <rel>] [--lifecycle-state <rel>]
```

`--design`은 `result.json`의 `design` 객체와 같은 스키마의 파일이거나, 호스트 `result.json` 자체(그 안의 `result.design`을 꺼낸다).

**게이트 (전부 exit 2 + stderr `error: <CODE> ...`)**

| 코드 | 조건 |
|---|---|
| `OWNER_NOT_APPROVED` | 영수증 없음 / `owner_approved !== true` |
| `DESIGN_SHA_MISMATCH` | 영수증 `design_sha256` ≠ design 바이트 canonical SHA |
| `APPROVAL_TASK_MISMATCH` | 영수증 `task` ≠ `--task` |
| `DESIGN_INVALID` | `nodes` 비었음 / 필수 키 누락 |
| `EDGE_FAIL_CLASS_INVALID` | 에지 `fail_class`가 빈 문자열·공백 / 중복 |
| `WORKFLOW_BODY_MODIFIED` | 출력 파일이 있는데 빈 스캐폴드 템플릿 바이트가 아님 |
| `CHECK_SCRIPT_FAILED` | 생성물이 `check_script.sh` 불통과 (임시파일 폐기, 대상 미변경) |

**출력 파일 쓰기 (구멍 3)**

1. 없음 → 생성. stdout `created <rel>`
2. 있음 + 내용이 `templates/workflow.template.js`를 `__TASK__`→task로 렌더한 것과 **바이트 동일** → 본문 채움. stdout `filled <rel>`
3. 있음 + 그 외 → `error: WORKFLOW_BODY_MODIFIED`, exit 2, 파일 불변

임시 파일에 쓰고 `check_script.sh` 통과 후에만 `os.replace`.

**본문 생성 규칙**

1. `agent()` prompt = 행의 `input`뿐. 컴파일러는 도메인 문장을 만들지 않는다.
2. 모델: producer = 행의 `model`. verifier = `vendor_tier.assign(evaluator_node, producer_model=행의 model)` → 메이커와 **다른 눈** 중 `cheapest_of`. 근거는 receipt에 `reason`으로 남는다.
3. `count_source == 'fixed'` 행 → 고정 칸 `agent()` + `<name>_verifier`.
4. `count_source != 'fixed'` 행 → `args.items` 팬아웃. predicate `it && it.needsJudgment === true`(구멍 5). 나머지는 `auto` + `reportDropped`. 팬아웃 에이전트는 **그 행의 스펙**을 쓴다(`nodes[i]` 금지).
5. `edges[]` → `routeByFailClass` handlers(`log(route)`만 — `route`는 라벨이지 JS가 아니다). fallback은 `unhandled`에 모은다.
6. `unhandled.length > 0` → `{ ok: false, fail_closed: 'UNHANDLED_FAIL_CLASS', unhandled, ... }` (구멍 6).
7. blocks는 템플릿처럼 **인라인 복사**. `import`/`require` 금지. `Date.now`/`Math.random`/`new Date()` 금지.
8. `meta`는 순수 리터럴.

**부수 산출물**

- `compile-receipt.json` — `{task, design_sha256, approval_sha256, nodes:[{name, model, effort, verifier_model, verifier_effort, reason}], compiled_at_source}`. stdout `receipt <rel>`.
- `lifecycle-state.json` — `{"nodes": {"OWNER_GATE": {"status":"PASS","receipt_sha256": sha256(approval.json 바이트)}}}`. stdout `lifecycle <rel>`. 이것이 구멍 2의 런 2 잠금이다.

---

## 런 2 — 도메인

```text
python3 scaffold.py       --target <cwd> --task <name>
python3 compile_workflow.py --design <runDir>/result.json --approval <approval.json> --task <name> --target <cwd>
bash check_script.sh .claude/workflows/<name>.js        # compile이 이미 돌림, 재확인
node codex_runner.mjs --script .claude/workflows/<name>.js \
     --args-file tasks/<name>/state/args.json \
     --lifecycle-state tasks/<name>/state/lifecycle-state.json --require-lifecycle
```

런 2 스크립트에 FIT/DESIGN 칸은 없다. 따라서 모든 `agent()`가 비-lifecycle phase이고, `OWNER_GATE`가 PASS가 아니면 runner가 `OWNER_GATE_NOT_PASSED`로 fail-closed한다.

---

## 위젯

`/progress`(`live_widget_server.py`) 유지. 데이터 정본은 runner `live-status.json` / `events.jsonl`. 공개 IA 매핑이며 Claude 위젯 소스 복제 없음. "Claude 위젯과 같음" 문구를 쓰지 않는다. 위젯 작업 패키지 없음.

---

## 구현 순서 (TDD, 실패 테스트 먼저)

| Task | 파일 | 테스트 |
|---|---|---|
| 1 | `templates/host-lifecycle.js`, `templates/host-routing-spec.json` | `tests/test_host_lifecycle.py` — axes 5, verdict enum, 부적합 2콜 종료, `owner_approved` 무시, 스텁 없음 |
| 2 | `scripts/compile_workflow.py` (신규) | `tests/test_compile_workflow.py` — 승인 게이트·SHA 바인딩·빈 템플릿만 채움·다른 눈 verifier·check_script·lifecycle-state |
| 3 | 컴파일 산출물 실행 | `tests/test_compile_workflow.py` — fake runner로 `needsJudgment===true` 1건만 spawn, unknown fail_class면 `ok:false` |
| 4 | `scripts/chat_tables.py` (신규) | `tests/test_chat_tables.py` — `result.json` → 표 + `design_sha256`가 compile이 받는 SHA와 동일 |
| 5 | `SKILL.md`, `references/tool-rules.md` | `tests/test_skill_md.py` — `chat_tables.py`·`compile_workflow.py`·승인 영수증 토큰 |
| 6 | 설치본 rsync | `bash tests/run.sh` exit 0 |

## 리스크

- 컴파일러가 도메인 프롬프트를 쓰기 시작하면 플러그인이 여행 도구가 된다. prompt = 행의 `input`만.
- 빈 템플릿 바이트 비교는 플러그인 템플릿이 바뀌면 "채움" 대신 "skip"으로 떨어진다. 안전한 방향의 실패다(사람 파일을 안 덮음).
- FIT `axes`를 모델이 대충 채워도 표는 올린다. 검증은 verifier `pass`.
- Codex 한도(`retry_not_before=2026-09-01T23:12:00+09:00`): 런 2의 Codex child만 막힌다. 설계·컴파일은 로컬.
