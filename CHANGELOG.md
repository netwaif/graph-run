# Changelog

## 0.3.1 — 2026-08-25
- model plan이 compiler/router/source-spec 실제 bytes와 node별 정규화 recommendation SHA를 검증하고 declared sources로 bounded replay한 semantic plan과 일치해야 하는 fail-closed provenance 계약으로 강화됨.
- raw prompt와 같거나 이를 통째로 포함한 public label을 거부/redaction하고 invalid option error에서 caller 값을 echo하지 않아 stdout/result metadata까지 누출을 차단함.
- 모든 `agent()` thenable을 동적 callback 발행과 다음 event-loop turn 기준의 stable quiescence까지 추적·정산하고 이후 발행을 latch함. 미소비 call과 처리되지 않은 비동기 callback 실패를 구조화된 run failure로 닫으며 terminal event를 마지막으로 유지하고 처리된 `parallel()` 슬롯의 `null` 의미는 보존함.

## 0.3.0 — 2026-08-25
- `cross-vendor-model-effort-router` JSON을 immutable model plan으로 컴파일하는 `codex_model_plan.py` 추가.
- CodexChild node의 안전 task/role, requested/observed model·effort, stderr Live View 지원.
- append-only `events.jsonl`, atomic `live-status.json`, runner/model-aware exact resume 추가.

## 0.2.0 — 2026-08-24
- Claude Code의 native `Workflow(...)` 경로를 유지하면서 Codex-native `codex_runner.mjs` 추가.
- ephemeral Codex child, 구조화 출력, durable run journal/result/transcripts, exact-input resume cache 지원.
- `.codex-plugin/plugin.json`과 호스트별 호출·상태·재개 문서 추가.

## 0.1.0 — 2026-08-21
- 최초 공개: /graph-run 스킬, 적합성 판정, scaffold.py, blocks.js, run-state 계약.
