# graph-run

Claude Code와 Codex용 그래프 엔지니어링 실행기. 한 스킬로 **적합성 판정 → 노드·에지·상태 설계 → 승인 → 호스트별 실행·재개**를 제공한다.

현재 plugin release는 **0.3.1**이다.

## 요구 사항
Python 3 (`scripts/scaffold.py`) · Node 22 이상 (`check_script.sh`, Codex runner) · Codex 경로는 설치된 `codex` CLI.

## 설치

Claude Code:

```
/plugin marketplace add netwaif/graph-run
/plugin install graph-run@graph-run
```

Codex:

```sh
codex plugin marketplace add netwaif/graph-run
codex plugin add graph-run@graph-run
```

로컬에서 바로 쓰려면 각 호스트의 marketplace add 명령에 이 저장소 경로를 넘긴다. `.claude-plugin/plugin.json`과 `.codex-plugin/plugin.json`을 함께 유지한다.

Claude Code 로컬 예:

```
/plugin marketplace add ~/ai-folder/dev/graph-run
/plugin install graph-run@graph-run
```

Codex 로컬 예:

```sh
codex plugin marketplace add /absolute/path/to/graph-run
codex plugin add graph-run@graph-run
```

## 사용

Claude Code:

```
/graph-run:graph-run 유튜브 영상 한 편 준비물 6종 만들기
```

Codex:

```text
$graph-run 유튜브 영상 한 편 준비물 6종 만들기
```

Claude Code는 내장 `Workflow(...)`를 사용한다. Codex는 Workflow 도구 대신 dependency-free `scripts/codex_runner.mjs`가 같은 Workflow JS 방언을 감싸고, 각 `agent()`를 ephemeral `codex exec` child로 실행한다. CodexChild Live View는 node의 안전 task/role, 요청 model/effort, status와 elapsed를 실시간 표시한다. 두 호스트 모두 "그래프로 돌려줘", "이 작업 그래프에 맞아?" 같은 자연어 요청으로도 스킬이 트리거된다.

과제가 그래프에 맞지 않으면(데이터에 따라 흐름이 갈리지 않으면) 더 가벼운 방법을 권고하고 끝난다.

## Codex runner 직접 호출

```sh
node plugins/graph-run/skills/graph-run/scripts/codex_runner.mjs \
  --script .claude/workflows/demo.js \
  --cwd /absolute/path/to/project \
  --args-file tasks/demo/state/args.json \
  --state-dir tasks/demo/state \
  --sandbox workspace-write \
  --model-plan tasks/demo/state/model-plan.json \
  --codex-home /absolute/path/to/canonical-codex-home
```

`--args '<json>'`도 지원하며 `--args-file`과 동시에 쓸 수 없다. `--model-plan`은 선택 사항이다. 재개는 `--resume-from <runId>`. stdout 마지막 한 줄은 JSON이고, `state-dir/runs/<runId>/` 아래에 journal, events, atomic live status, result, node/cache records, redacted command metadata와 transcripts가 남는다. prompt는 shell을 거치지 않는다.

> **신뢰 경계:** Node `vm`은 보안 샌드박스가 아니다. runner는 승인된 로컬 Workflow 스크립트만
> 실행한다. `check_script.sh`는 문법·재개 계약 가드이지 적대적 JavaScript 격리 수단이 아니다.

## CodexChild 3티어 model plan

graph-run은 model routing heuristic을 복사하지 않는다. 설치된 `cross-vendor-model-effort-router`를 실행 전에 호출하는 compiler가 immutable plan을 만들고 runner는 그 plan만 검증·소비한다. plan은 compiler identity/version/source/SHA, router identity/version/source/SHA, source-spec absolute path/SHA, node별 정규화 recommendation과 `recommendation_sha256`을 포함한다. runner는 선언된 세 파일의 실제 bytes와 recommendation canonical JSON SHA를 다시 계산하고, 선언된 compiler/router/spec으로 plan을 bounded replay해 semantic equality와 task/role/model/effort 일치를 확인한 뒤에만 child를 시작한다. 이는 **same-UID 로컬 재현성·무결성 계약**이며 cryptographic signer나 제3자 서명을 뜻하지 않는다. routing spec의 `task`는 Live View에 표시할 짧은 안전 라벨이고, `router_task`는 advisor에 전달할 분류 설명이다. raw agent prompt를 넣지 않는다.

```json
{
  "schema_version": "codexchild.routing-spec.v1",
  "surface": "codex",
  "nodes": {
    "architecture": {
      "task": "API 경계 설계",
      "router_task": "High-failure-cost architecture decision and risk gate",
      "role": "decision-maker",
      "axes": {"verifiable": "partial", "failcost": "high", "volume": "low", "depth": "deep"},
      "axes_ext": {"handoff_cost": "high", "spec_readiness": "executable", "decomposability": "single", "context_dependency": "high", "verifier_available": "yes"},
      "optimization_goal": "quality"
    },
    "implementation": {
      "task": "기능 구현",
      "router_task": "Implementation from an executable specification with deterministic tests",
      "role": "implementation-producer",
      "axes": {"verifiable": "yes", "failcost": "mid", "volume": "low", "depth": "mid"},
      "axes_ext": {"handoff_cost": "high", "spec_readiness": "executable", "decomposability": "single", "context_dependency": "high", "verifier_available": "yes"},
      "optimization_goal": "quality"
    },
    "mechanical": {
      "task": "결정적 추출",
      "router_task": "Mechanical extraction with an exact verifier",
      "role": "mechanical",
      "axes": {"verifiable": "yes", "failcost": "low", "volume": "high", "depth": "shallow"},
      "axes_ext": {"handoff_cost": "low", "spec_readiness": "executable", "decomposability": "independent", "context_dependency": "low", "verifier_available": "yes"},
      "optimization_goal": "cost"
    }
  }
}
```

```sh
python3 plugins/graph-run/skills/graph-run/scripts/codex_model_plan.py \
  --router /absolute/path/to/cross-vendor-model-effort-router/router.py \
  --spec tasks/demo/state/routing-spec.json \
  --output tasks/demo/state/model-plan.json
```

위 node들은 축과 역할 선언 예시일 뿐 static model mapping이 아니다. model/effort 선택 규칙의 단일 정본은 external router이며, 실제 실행 권위는 compiler가 저장한 plan과 SHA다. Workflow node는 plan key와 안전 라벨을 명시한다.

```js
const result = await agent(prompt, {
  name: 'implementation',
  task: '기능 구현',
  role: 'implementation-producer',
  phase: 'Build',
  schema,
})
```

Live View 예:

```text
CodexChild Run gr_...
NODE       TASK       ROLE                     MODEL_REQ        EFFORT_REQ  MODEL_OBS  EFFORT_OBS  OBS_STATUS              STATUS   ELAPSED
node-0001  기능 구현  implementation-producer  gpt-5.6-terra  medium      -          -           requested_not_verified  running  1240ms
```

- stderr: 사람용 Live View. raw prompt·child text 미포함.
- `events.jsonl`: `node_queued`·`node_start`·`node_activity`·`node_end`·`node_failed` append-only 사건.
- `live-status.json`: queued/running/done/failed atomic snapshot.
- stdout: 기존 최종 한 줄 JSON.
- `model_requested`/`effort_requested`는 요청 증거다. provider JSON event가 해당 요청 축의 실제 값을 주는 경우에만 그 축이 검증된다. 하나라도 미관측이면 `requested_not_verified`, 전부 관측됐지만 값이 다르면 `observed_mismatch`, 전부 일치할 때만 `observed`다. Live View는 requested/observed 열을 절대 합치지 않는다.
- runner source SHA, model plan SHA, model, effort는 resume signature에 들어가므로 code나 route가 바뀌면 cache miss다.
- label이 raw prompt와 정확히 같으면 `AGENT_LABEL_EQUALS_PROMPT`로 거부한다. label 안에 raw prompt 전체가 포함되면 public/durable 표면에서 `[REDACTED]`로 치환하고, invalid option error도 caller 값을 echo하지 않는다. 긴 prompt 안에 포함된 짧은 정상 task phrase는 그대로 둔다.
- Codex workflow의 모든 `agent()` 반환 thenable은 `await` 또는 Promise handling으로 소비해야 한다. runner는 동적 callback에서 새로 발행된 call까지 다음 event-loop turn 기준의 stable quiescence에 도달할 때까지 정산한 뒤 `agent()` 발행을 닫는다. 소비되지 않은 호출은 `AGENT_RESULT_UNCONSUMED`, 처리되지 않은 비동기 Promise callback 실패는 `AGENT_CALLBACK_FAILED`, 정산 종료 뒤 호출은 node event를 쓰기 전에 `AGENT_CALLS_CLOSED`로 run을 실패시킨다. terminal `run_end` 뒤에는 node event가 올 수 없다. `parallel()`이 의도적으로 처리한 실패 슬롯은 기존대로 `null`이다.

## 설정
대상 폴더에 `graph-run.config.json`을 두고 `--config`로 넘기면 경로를 바꿀 수 있다. 다섯 키만 인식하며, 값은 대상 폴더 안의 상대 경로여야 한다(절대 경로·상위 탈출은 거부). 모르는 키는 stderr에 경고만 내고 진행한다.

| 키 | 기본값 | 뜻 |
|---|---|---|
| `workflows_dir` | `.claude/workflows` | 워크플로우 스크립트 폴더 |
| `tasks_dir` | `tasks` | task 루트 폴더 |
| `state_dir` | `state` | task 안의 상태 폴더 |
| `artifacts_dir` | `artifacts` | task 안의 산출물 폴더 |
| `state_file` | `run-state.json` | run-state 파일 이름 |

```json
{ "workflows_dir": ".claude/workflows", "tasks_dir": "tasks" }
```

## 무엇이 들어 있나
- `skills/graph-run/SKILL.md` — 6단계 절차
- `references/` — 판정 축 · 3요소 계약 · Workflow 도구 규칙 · run-state 계약
- `templates/` — 조립 블록(`blocks.js`) · 워크플로우 템플릿 · run-state · 채점표 뼈대
- `scripts/scaffold.py` — 결정적 설치기(기존 파일 보존, 경로 설정 가능)
- `scripts/codex_model_plan.py` — external router JSON을 immutable CodexChild model plan으로 컴파일
- `scripts/codex_runner.mjs` — dependency-free Codex-native Workflow host runner
- `examples/` — 폴더 추가 = 예제 등록

## 테스트
`tests/run.sh` — 결정적·오프라인.

## 라이선스
MIT
