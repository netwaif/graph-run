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
  model-plan.json          # 검증 후 run에 고정한 model/effort 계획(선택 사용)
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

`run.json`의 `runnerHash`는 실행한 `codex_runner.mjs` 실제 bytes, `modelPlanHash`는 run-local `model-plan.json` 실제 bytes의 SHA-256이다. Codex 재개는 같은 `--state-dir`에 `--resume-from <runId>`를 더한다. prior run의 성공 노드 중 runner/prompt/schema/cwd/sandbox/input/script hash와 `modelPlanHash`·model·effort가 전부 일치하는 것만 hit다. 어느 코드·입력·route 결정이든 바뀌면 child를 다시 실행한다. 새 run도 별도 runId와 전체 journal/events/live-status/result/node/cache/transcripts를 가진다.
