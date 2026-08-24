# Changelog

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
