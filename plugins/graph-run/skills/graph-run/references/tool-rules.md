# Workflow 방언과 호스트 런타임 규칙

- `export const meta = { name, description, phases }`는 **순수 리터럴**. 변수·함수 호출·템플릿 보간 금지. `check_script.sh`가 검사.
- 스크립트 안에서 `Date.now()`·`Math.random()`·무인자 `new Date()`는 throw된다(재개 보호). 타임스탬프는 `args`로 넣거나 반환 뒤 바깥에서 찍는다.
- `import`/`require` 불가. 블록은 스크립트 본문에 복사(템플릿에 이미 복사돼 있음).
- `parallel()`은 thunk를 실제 호출하며 throw한 슬롯을 `null`로 바꾼다 — 결과에는 `.filter(Boolean)`을 적용한다. `pipeline()`은 주어진 순서대로 하나씩 실행한다.
- `schema` 옵션으로 구조화 출력을 강제한다. 검수 노드는 `verdictSchema()` 기반.
- 규모: 기본 guideline medium(에이전트 15개 미만). 큰 과제는 Workflow를 단계별로 나눠 호출한다(한 Workflow에 합치지 않는다).
- `pipeline()`이 기본. `parallel()` 배리어는 전체 결과가 필요할 때만.
- 반환값·`runId`·`transcriptDir`는 호출 직후 run-state에 기록한다. `journal.jsonl`이 노드별 결과의 정본.
- `phase` 옵션으로 진행 그룹을 명시한다(`pipeline` 안에서 전역 `phase()`는 경합).
- 누락·절삭은 `log()`로 보고한다.

## Claude Code

- 내장 `Workflow({ scriptPath, args, resumeFromRunId })`를 그대로 사용한다.
- 사용자가 스킵하거나 API 오류가 난 `agent()`는 `null`일 수 있다.
- 같은 script+args 재개는 Workflow 도구의 캐시 계약을 따른다.

## Codex

- `scripts/codex_runner.mjs`를 Node 22+로 실행한다. runner는 별도 패키지나 MCP를 요구하지 않는다.
- 모델 선택이 필요한 graph는 실행 전에 `scripts/codex_model_plan.py --router <router.py> --spec <routing-spec.json> --output <model-plan.json>`으로 immutable plan을 만든다. plan은 compiler/router/source-spec의 absolute source와 SHA-256, 정확한 identity/version, node별 정규화 recommendation과 `recommendation_sha256`을 담는다. runner는 세 source의 실제 bytes와 canonical recommendation JSON을 독립 재계산하고 declared compiler/router/spec을 bounded replay해 plan semantic equality를 확인한다. 이는 **same-UID 로컬 재현성·무결성 계약**이지 cryptographic signer 주장이나 외부 서명이 아니다. `cross-vendor-model-effort-router`는 그래프 밖 advisor이고 classify/router LLM 노드가 아니다. runner는 heuristic을 복제하지 않고 plan만 검증·소비한다.
- `--script`, `--cwd`, `--args` 또는 `--args-file`, `--state-dir`, `--sandbox`, 선택적 `--model-plan`을 전달하고 canonical `CODEX_HOME`을 `--codex-home` 또는 환경으로 명시한다.
- `agent(prompt, {name, task, role, model, effort, schema, phase})`의 label은 Live View용 안전 값이다. raw prompt와 정확히 같은 label은 `AGENT_LABEL_EQUALS_PROMPT`로 거부하고, label이 raw prompt 전체를 포함하면 public/durable label 표면에서 `[REDACTED]`로 치환한다. invalid option error는 caller 값을 echo하지 않는다. 긴 prompt가 짧은 정상 task label을 포함하는 경우에는 label을 보존한다. raw prompt는 stderr, `events.jsonl`, `live-status.json`, command/result metadata에 출력하지 않는다. model plan을 쓰면 `name`은 plan key와 일치해야 하고 중복 model/effort override가 충돌하면 fail-closed다.
- child는 요청 model이 `grok-`로 시작하면 Grok CLI, `gemini-`면 Gemini CLI, `opus`/`sonnet`/`haiku`/`fable`/`claude-`면 Claude CLI, 그 외(gpt-5.6-sol/terra/luna·imagegen MCP 포함)는 Codex CLI다. 한 그래프에서 이 네 자식을 칸마다 섞는다. 모델 문자열은 작업 특성·난이도 티어(`scripts/vendor_tier.py`, routing spec `assignment=work-tier`)가 정한다: 고위험 유일 판단=Claude opus(effort medium, 프론티어에 high를 얹지 않음), 중간 설계=Claude fable(어려운 경우 mid 모델에 high effort), 구조화 로컬 채움=Claude sonnet, 단순 사실=Claude haiku(effort medium), 대량 추출=Gemini flash(map-reduce만 low), 독립 검수=Grok medium, 난이도 높은 구현=gpt-5.6-sol medium, 보통 구현=terra medium, 스캐폴드=luna medium. 모델 티어와 effort를 같은 방향으로 묶지 않는다.
- `model_requested`·`effort_requested`와 `model_observed`·`effort_observed`를 분리하고 Live View에서도 별도 열로 표시한다. 요청 축 하나라도 관측되지 않으면 `requested_not_verified`, 전부 관측됐지만 값이 다르면 `observed_mismatch`, 전부 일치할 때만 `observed`다. unrequested 축의 provider self-report는 요청 축을 검증하지 않으며, 요청값을 관측값으로 복사하지 않는다.
- 모든 `agent()` 반환 thenable은 `await` 또는 Promise handling으로 소비해야 한다. runner는 동적 callback에서 추가 발행된 call까지 다음 event-loop turn 기준의 stable quiescence에 도달한 뒤 `agent()` 발행을 latch하고 terminal 상태를 기록한다. 소비되지 않은 호출은 `AGENT_RESULT_UNCONSUMED`, 처리되지 않은 비동기 Promise callback 실패는 `AGENT_CALLBACK_FAILED`, latch 뒤 호출은 node event 전에 `AGENT_CALLS_CLOSED`로 닫는다. 실패 child의 `node_failed`는 terminal failed `run_end`보다 먼저 기록되고 terminal event 뒤에는 node event가 올 수 없다. 직접 awaited child의 nonzero·잘못된 구조화 출력은 run을 실패시킨다. `parallel()`이 소비하고 처리한 슬롯 throw는 기존 의미대로 `null`이며 전역 실패로 승격하지 않는다.
- 재개는 `--resume-from <runId>`다. prompt/schema/cwd/sandbox/input/script hash뿐 아니라 `modelPlanHash`·model·effort가 모두 같은 노드만 재사용한다.
- 사람용 Live View는 stderr, 자동화 사건은 append-only `events.jsonl`, 현재 snapshot은 atomic `live-status.json`, 최종 machine result는 stdout 한 줄 JSON으로 분리한다.
- `live-status.json`의 `nodes`는 실행 시작 시 `FIT`·`DESIGN`·`OWNER_GATE`·`SCAFFOLD`를 `kind=lifecycle`·`selectable=true`로 시드하고 `lifecycle_seed` 사건을 낸다. `--lifecycle-state`가 있으면 영수증 SHA가 있는 PASS/FAIL/WAITING_OWNER로 덮는다. `--require-lifecycle`이면 `OWNER_GATE`가 PASS가 아닌 실행 노드(`phase`가 그 넷이 아닌 `agent()`)는 `OWNER_GATE_NOT_PASSED`로 막는다. `phase`가 FIT/DESIGN/OWNER_GATE/SCAFFOLD인 agent는 해당 lifecycle 노드 상태를 running→PASS/FAIL로 올린다. 시드만으로 판정을 지어내지 않는다.
- transcript의 `stdout.txt`·`stderr.txt`·`last-message.txt`에는 provider output이 포함될 수 있다. 이는 문서화된 private run artifact 경계이며, `command.json`은 prompt와 prompt를 통째로 포함한 label/argument를 계속 redaction한다.
- runner는 전역 max-turn/token budget이나 자동 retry를 추가하지 않는다. 네트워크를 여는 경로는 명시적인 Codex·Grok·Claude·Gemini child뿐이다.
- Node `vm`은 보안 샌드박스가 아니다. 승인 게이트를 통과한 로컬 Workflow만 실행하며,
  `check_script.sh`를 적대적 JavaScript 격리 수단으로 과장하지 않는다.
