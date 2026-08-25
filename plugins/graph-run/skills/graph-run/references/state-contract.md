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

## Claude Code 재개

1. run-state를 읽는다. `phase`가 `running`/`blocked`면 마지막 `runs[-1].runId`를 취한다.
2. `Workflow({ scriptPath: '.claude/workflows/<task>.js', resumeFromRunId: '<runId>' })`.
3. 반환 후 `runs[]`에 새 항목 추가, `phase` 갱신.

## Codex runner 상태

`codex_runner.mjs --state-dir tasks/<task>/state`는 다음 경로를 직접 durable하게 쓴다.

```text
tasks/<task>/state/runs/<runId>/
  run.json                 # runnerVersion/runnerHash, script/args hash, cwd, sandbox, resume source
  model-plan.json          # source bytes + recommendation provenance 검증 후 고정한 계획(선택 사용)
  journal.jsonl            # run/phase/log/node 사건 정본
  events.jsonl             # node_queued/start/activity/end/failed append-only 사건
  live-status.json         # queued/running/done/failed 현재 상태 atomic snapshot
  result.json              # machine-readable success/failure와 반환값
  cache.jsonl              # 노드별 cache hit/miss와 입력 hash
  nodes/node-*.json        # signature, status, value 또는 error
  transcripts/node-*/
    command.json           # prompt를 hash로 치환한 redacted argument metadata
    output-schema.json     # schema 사용 시
    last-message.txt
    stdout.txt
    stderr.txt
```

`stdout.txt`·`stderr.txt`·`last-message.txt`는 provider output을 담을 수 있는 private transcript artifact다. 반면 `command.json`은 raw prompt를 저장하지 않으며 prompt SHA placeholder와 redacted public label만 기록한다.

`run.json`의 `runnerHash`는 실행한 `codex_runner.mjs` 실제 bytes, `modelPlanHash`는 run-local `model-plan.json` 실제 bytes의 SHA-256이다. model plan은 compiler/router/source-spec absolute source와 64-hex SHA, identity/version, node별 정규화 recommendation과 `recommendation_sha256`이 모두 있어야 한다. runner는 선언된 파일 bytes와 canonical recommendation SHA를 재계산하고 declared compiler/router/spec을 bounded replay해 semantic plan 및 task/role/model/effort payload 일치를 확인한다. 이 provenance는 **same-UID 로컬 재현성·무결성 계약**이며 cryptographic signer나 외부 attestation이 아니다.

Codex 재개는 같은 `--state-dir`에 `--resume-from <runId>`를 더한다. prior run의 성공 노드 중 runner/prompt/schema/cwd/sandbox/input/script hash와 `modelPlanHash`·model·effort가 전부 일치하는 것만 hit다. 어느 코드·입력·route 결정이든 바뀌면 child를 다시 실행한다. 새 run도 별도 runId와 전체 journal/events/live-status/result/node/cache/transcripts를 가진다.

발행된 모든 `agent()` thenable은 `await` 또는 Promise handling으로 소비되어야 한다. runner는 callback에서 동적으로 추가 발행된 call까지 다음 event-loop turn 기준의 stable quiescence에 도달한 후 `agent()` 발행을 latch하고 terminal 상태를 기록한다. 소비되지 않은 call은 `AGENT_RESULT_UNCONSUMED`, 처리되지 않은 비동기 callback 실패는 `AGENT_CALLBACK_FAILED`, latch 뒤 call은 node event를 만들기 전에 `AGENT_CALLS_CLOSED`로 run/live-status/result/exit code를 failure에 맞춘다. 실패 child의 `node_failed`는 terminal `run_end(status=failed)`보다 먼저 오고 terminal event는 항상 마지막이다. `parallel()`이 소비하고 처리한 실패 슬롯은 `null`로 남아 workflow가 결정할 수 있다.
