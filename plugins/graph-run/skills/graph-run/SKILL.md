---
name: graph-run
description: Use when the user wants to run a task as a graph (isolated-context nodes, code-decided edges, externalized state) in Claude Code or Codex, or asks whether a task fits graph engineering. Triggers on "/graph-run <과제>", "$graph-run", "그래프로 돌려줘", "그래프 엔지니어링으로 해줘", "이 작업 그래프에 맞아?", "워크플로우 그래프 설계해줘", "노드로 쪼개서 실행". Starts with a fit check, then design → approval gate → scaffold → host-native Workflow or Codex runner → resumable state.
---

# graph-run — 그래프 엔지니어링 실행기

어떤 과제든 **노드(격리 컨텍스트)·에지(코드 분기)·상태(외부 파일)**로 설계해 실행한다. 도메인 내용은 이 스킬에 없다 — 과제마다 설계한다. 원칙: **판단은 모델에, 신뢰성은 코드에.**

절차는 6단계이며 순서를 건너뛰지 않는다. 각 단계에서 지정된 참조 파일을 **읽고** 진행한다.

호스트를 먼저 식별하고 실행 경로를 섞지 않는다.

- **Claude Code:** `/graph-run:graph-run <과제>` → 내장 `Workflow(...)` 도구.
- **Codex / Grok / Claude / Gemini:** `$graph-run <과제>` → `scripts/codex_runner.mjs`. 런 1(호스트) 스크립트는 `templates/host-lifecycle.js`이며 **FIT/DESIGN만** producer+verifier(+1 retry)로 돌고 항상 OWNER_GATE에서 멈춘다. FIT `verdict`는 enum 4갈래(session/loop/subagent/graph)라 그 밖 값은 스키마로 fail-closed되고, 부적합 verdict나 `axes` 5개 미달은 DESIGN을 부르지 않고 그 자리에서 정상 종료한다. 칸마다 다른 자식. 배분은 `vendor_tier.assign`: 메이커와 다른 눈(다른 모델)만 검수 후보, 그중 `cheapest_of`. 프론티어는 medium→high→max→ultra, Claude `ultra`는 CLI에 `xhigh`. Fable은 Opus보다 비싸서 중간 설계에 쓰지 않는다. DESIGN은 노드 표(이름·입력·schema·모델·격리·개수 결정)와 에지 표(`fail_class`→경로)를 낸다. 지시 채팅 표는 호스트 런 `result.json`의 `result.fit.axes`·`result.design.nodes`를 그대로 찍는다 — 산문으로 재구성하지 않는다. 승인 실물은 `approval.json`(task · `design_sha256` = 설계 canonical SHA · `owner_approved`)이고, `scripts/compile_workflow.py`가 그 승인을 기계 조건으로 검사한 뒤에만 `.claude/workflows/<이름>.js`를 만들며, 도메인 그래프는 그 파일을 런 2로 실행한다.

두 호스트 모두 "그래프로 돌려줘" 같은 자연어 요청으로 같은 0~5 절차를 탄다. Claude의 내장 `Workflow(...)` 경로는 그대로 유지한다.

## 0. 적합성 판정 — `references/fit-criteria.md`
과제를 축별 질문에 대조해 네 갈래 중 하나로 판정한다: 일반 세션 권고 / 루프 권고 / 서브에이전트 팬아웃 권고 / 그래프 진행. **어느 결과든 근거를 축별 표로 보여준다** — 적합 판정이어도 표는 생략하지 않는다. Codex/Hermes 호스트에서는 이 표의 정본이 런 1 `result.json`의 `result.fit.axes`이며, 그 JSON 행을 그대로 표로 찍는다(산문 꾸미기 금지). 부적합이면(그래프 진행이 아니면) 더 가벼운 방법을 구체적으로 안내하고 **여기서 끝낸다**(설치하지 않는다 — 이것은 오류가 아니라 정상 종료다). 경계면 Claude Code는 `AskUserQuestion`, Codex는 사용자 입력 요청으로 선택을 받는다.

## 1. 설계 제시 — `references/principles.md`
대상 폴더를 탐색한 뒤 아래를 표로 제시한다:
- 노드 표: 이름 · 입력(격리 범위) · 출력 schema · 모델 · 격리 이유
- Codex node에는 안전한 `name`·`task`·`role`, router 입력 축, 요청 model/effort를 model-plan으로 고정할지 여부
- 에지: 코드 분기 목록 · `fail_class` 목록과 각 경로 · 배리어가 있다면 왜 필요한지
- 데이터 결정 팬아웃 지점: 무엇이 노드 수를 정하는지, 판단 불필요 건은 어떻게 코드가 통과시키는지
- 상태: run-state 필드 · 사람 게이트 목록(그래프 밖) · 기계 체크 목록(bash)
- 규모 추정(에이전트 수). 15개 이상이면 Workflow를 나눈다.
설계 제시는 간결하게 — 표와 한 줄 설명. 장황한 서술 금지.

## 2. 승인 게이트
Claude Code는 `AskUserQuestion`, Codex는 사용자 입력 요청으로 승인을 받는다. 수정 요청이면 1로 돌아간다. **승인 전에 파일을 만들지 않는다.**

## 3. 설치·작성 — `references/tool-rules.md`, `references/state-contract.md`
1. `python3 <이 스킬 폴더>/scripts/scaffold.py --target <폴더> --task <이름> [--config graph-run.config.json]` — 각 줄이 `created <상대경로>` 또는 `skipped <상대경로>`로 출력된다. 이 줄들을 사용자에게 그대로 보여준다. 기존 파일은 덮어쓰지 않는다(멱등). task 이름이 잘못됐거나 `--config` 파일이 없거나 JSON이 아니면 종료코드 2와 `error: ...`를 stderr에 낸다 — 이 경우 사용자에게 원인을 보여주고 고쳐서 재시도한다.
2. `.claude/workflows/<이름>.js`의 본문을 설계대로 채운다. 블록(`verdictSchema`·`routeByFailClass`·`withRetry`·`dedupBy`·`fanoutByData`·`reportDropped`)은 템플릿에 이미 복사돼 있다. `import` 금지.
   - **Codex/Hermes 호스트**는 손으로 채우지 않고 결정적 컴파일러를 쓴다: `python3 <이 스킬 폴더>/scripts/compile_workflow.py --design <런1 result.json 또는 design.json> --approval tasks/<이름>/state/approval.json --task <이름> --target <폴더>`. 승인 게이트는 기계 조건이다 — `owner_approved`가 true가 아니면 `OWNER_NOT_APPROVED`, 승인 표와 설계 canonical SHA가 다르면 `DESIGN_SHA_MISMATCH`, task 불일치는 `APPROVAL_TASK_MISMATCH`로 exit 2. 출력 파일은 없으면 생성(`created`), scaffold가 깐 빈 템플릿 본문 그대로면 채움(`filled`), 사람이 고친 파일·기존 산출물은 `WORKFLOW_BODY_MODIFIED`로 거부하고 건드리지 않는다. 팬아웃 predicate는 `needsJudgment === true`(명시 opt-in), 모르는 `fail_class`는 런 2 결과에 `fail_closed: UNHANDLED_FAIL_CLASS`로 남는다(성공 아님). 성공 시 `tasks/<이름>/state/compile-receipt.json`(design SHA + 노드별 maker/verifier 모델 — verifier는 `vendor_tier.assign`이 producer를 제외한 다른 눈)과 `tasks/<이름>/state/lifecycle-state.json`(OWNER_GATE PASS + approval 파일 bytes SHA 영수증)을 쓴다. 런 2는 이 lifecycle-state와 `--require-lifecycle`로만 돈다.
3. Codex에서 모델 조합을 쓰면 node별 안전 `task` 라벨·`role`·`router_task`·축을 routing spec에 적고 `python3 <이 스킬 폴더>/scripts/codex_model_plan.py --router <cross-vendor router.py> --spec <routing-spec.json> --output tasks/<이름>/state/model-plan.json`을 실행한다. stdout receipt와 plan SHA를 보존한다. compiler output은 compiler/router/source-spec source+SHA와 node별 normalized recommendation+SHA를 포함하며 runner가 실제 bytes와 canonical JSON을 다시 검증한다. 이는 same-UID 무결성 계약이지 cryptographic signer가 아니다. router는 실행 전 advisor이며 그래프 안 classify/router agent가 아니다.
4. 채점표가 필요하면 `templates/checklist.md`를 `tasks/<이름>/checklist.md`로 복사한 뒤 파일 안의 `__TASK__`를 task 이름으로 바꾸고 내용을 채운다.
5. `bash <이 스킬 폴더>/scripts/check_script.sh .claude/workflows/<이름>.js` — 통과 전 실행 금지. Workflow 방언(최상위 `await`·`return`)은 정상 처리한다. 구문 오류, `export const meta = {` 누락, `meta`에 `name:`/`description:` 누락, `meta`가 순수 리터럴이 아닌 경우(템플릿 보간·함수 호출 포함), 문자열·주석 밖의 금지 호출(`Date.now(`·`Math.random(`·`new Date()`·`import(`·`require(`)이 있으면 실패한다 — 실패하면 3.2로 돌아가 고친다.
6. run-state `phase`를 `scaffolded`로, 승인 게이트를 `gates`에 기록.

> 참고: 위 경로(`.claude/workflows/<이름>.js`, `tasks/<이름>/state/...`)는 기본값이다. `--config`를 썼다면 3.1에서 지정한 실제 경로를 따른다(4단계도 동일).

## 4. 실행
호출 전 run-state `phase`를 `running`으로 기록한 뒤 호스트별 경로 하나만 사용한다.

**Claude Code:** 기존 내장 경로를 유지한다.

```js
Workflow({ scriptPath: '.claude/workflows/<이름>.js', args: {...} })
```

반환 즉시 `runs[]`에 runId·transcriptDir·summary를 기록하고 `journal.jsonl`·`agent-*.jsonl`을 `tasks/<이름>/state/run-records/<runId>/`로 복사한다.

**Codex:** Node 22+에서 dependency-free host runner를 호출한다. `CODEX_HOME`은 현재 설치의 canonical 경로를 명시한다. args는 JSON 문자열 또는 파일 중 하나만 쓴다.

```text
node <이 스킬 폴더>/scripts/codex_runner.mjs \
  --script .claude/workflows/<이름>.js \
  --cwd <대상 폴더> \
  --args-file tasks/<이름>/state/args.json \
  --state-dir tasks/<이름>/state \
  --sandbox workspace-write \
  --model-plan tasks/<이름>/state/model-plan.json \
  --lifecycle-state tasks/<이름>/state/lifecycle-state.json \
  --require-lifecycle \
  --codex-home <canonical CODEX_HOME>
```

runner는 드라이 체크 후 `agent`·`parallel`·`pipeline`·`phase`·`log`를 제공하고, 각 `agent()`를 요청 model이 `grok-*`이면 Grok CLI, `gemini-*`이면 Gemini CLI, `opus`/`sonnet`/`haiku`/`fable`/`claude-*`이면 Claude CLI, 그 외는 `codex exec` 자식으로 실행한다. gemini-cli 개인 무료 티어가 닫힌 환경(2026-08 Antigravity 이관)에서는 `--gemini-bin <이 스킬 폴더>/scripts/agy_gemini_shim.sh`로 gemini 자식을 Antigravity CLI(`agy`)에 태운다 — 심이 모델 치환 사실을 stderr에 남긴다. 라이프사이클 Live View는 `scripts/live_view.py --task-dir <task>`이며, 칸 드릴다운은 `scripts/live_widget_server.py`의 `/progress`다. 공개 IA(Claude `/workflows` 페이즈→에이전트, Codex `/agents` 상태, Grok dashboard 버킷)를 우리 `live-status`/`events.jsonl`에 매핑한 것이다. Claude 내장 위젯 소스를 복제하지 않는다. model plan은 declared compiler/router/spec으로 bounded replay해 semantic equality를 통과해야 한다. 모든 `agent()` thenable은 await/Promise handling으로 소비해야 하며 동적 발행까지 다음 event-loop turn 기준의 stable quiescence에 도달한 뒤 발행을 닫고 terminal 상태를 기록한다. 미소비 call은 `AGENT_RESULT_UNCONSUMED`, 처리되지 않은 비동기 callback 실패는 `AGENT_CALLBACK_FAILED`, 정산 종료 뒤 call은 `AGENT_CALLS_CLOSED`로 fail-closed지만 `parallel()`이 처리한 실패 슬롯은 `null` 의미를 유지한다. 사람용 CodexChild Live View는 stderr에 안전 `task`·`role`·model·effort·status·elapsed만 출력한다. raw prompt와 같은 label은 거부하고 raw prompt 전체를 포함한 label은 public/durable 표면에서 redaction하며 invalid option error도 caller 값을 echo하지 않는다. 자동화 사건은 append-only `events.jsonl`, 현재 상태는 atomic `live-status.json`, 최종 stdout 한 줄은 machine-readable JSON이다. `runId`·`transcriptDir`·결과를 run-state `runs[]`에 기록하고 `phase`를 `done` 또는 `blocked`로 바꾼다.

반환이 null이거나 일부만 왔으면 각 호스트의 `journal.jsonl`을 정본으로 보고하고 재개 줄을 함께 제시한다. Claude는 `resumeFromRunId`, Codex는 같은 state dir에 `--resume-from <runId>`를 사용한다.

## 5. 보고
간결하게: 결과 요약 · **코드로 처리한 조정 목록**(재시도·분기·dedup·누락 보고) · 사람 보고로 빠진 `fail_class` 건 · 재개 방법 한 줄.

## 예제
`<이 스킬 폴더>/../../examples/*/README.md`(플러그인 루트의 `examples/`)를 나열해 참고본으로 제시한다(고정 목록 없음 — 폴더 추가가 곧 등록). 해당 파일이 없으면 이 절은 생략한다.

## 하지 말 것
- 적합성 판정 없이 설치 · 승인 없이 파일 생성 · 드라이 체크 없이 실행
- classify/router 에이전트 노드 · 메이커 로그를 검수에 전달 · 무조건 재시도
- 템플릿에 도메인 노드 목록 하드코딩
