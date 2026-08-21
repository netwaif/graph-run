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
