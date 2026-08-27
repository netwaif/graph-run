# CodexChild v0.3.1 Independent Review Errata

errata_id: `GRAPH-RUN-CODEXCHILD-V031-REVIEW-ERRATA-20260825`
created_at: `2026-08-25T10:40:56+0900`
status: `V031_INDEPENDENT_REVIEW_REJECT_BLOCKERS_REMAIN`
compression_ready: `false`
supersedes_as_current: `GRAPH-RUN-CODEXCHILD-V030-COMPRESSION-20260825`
parent_mission_status: `OPEN_RECOVERY_NOT_COMPLETE`

## Why this errata exists

The v0.3.0 compression packet remains an immutable historical checkpoint with valid save/hash receipts, but it is not the current completion authority. A separate session found three real v0.3.0 blockers, produced an uncommitted v0.3.1 repair, and marked it `READY_FOR_INDEPENDENT_REVIEW`. The independent R3 review then found that the repair still has three blocker variants. This session independently reproduced them against the exact current working bytes.

Review session: `@session:default/20260825_094822_45c2ee`.

## Current source state

- Worktree: `/Users/gimsuyeong/Developer/graph-run-worktrees/codex-native-runtime-20260824`.
- Branch: `codex/codex-native-runtime-20260824`.
- HEAD remains `c3dc59750024b23919912839b03d15e322686df5`.
- v0.3.1 source is uncommitted: 14 tracked files modified plus `tests/test_codexchild_v031_repair.py` and untracked reports.
- Runner SHA: `affbf03909232e49f3c7ceb2c4e047c85a05a45e92e545746832ad6bc6eb6324`.
- Compiler SHA: `4cec71cb5cd2c05f0938e1c26451a4ac849983a4276d0aec95fafe362a3748fe`.
- Repair test SHA: `7c64e6d7240a50e9a5ba8a4197f649450f3fa16fc1cf0c84f2404f8c81d6772b`.
- Tracked diff SHA: `de6288c237fb766c1491431b84b16b2ca412fa605cc14f4d5013e43c72a9c671`.
- Repair receipt SHA: `4d82a193fcbfdf7b61e6bc00c345d8c53fad42d6fb56e32e9569b754cf7cc04a`.
- No matching active writer process was found at errata capture.

## What passed but is insufficient

- `python3 tests/test_codexchild_v031_repair.py`: 11 tests PASS.
- Full `bash tests/run.sh`: 75 Python tests + Node blocks, `ALL TESTS PASS`.
- `git diff --check`: PASS.

These tests do not cover the three adversarial variants below, so green baseline tests are not a final acceptance gate.

## Blocking finding 1 — invalid option leaks raw prompt into result metadata

Current source validates effort before converting it to a redacted public label. `codex_runner.mjs:478-479` embeds the caller value in `Unsupported effort: ${effort}`.

Independent reproduction:

```json
{"probe":"raw_prompt_invalid_effort","exit":1,"ok":false,"code":"AGENT_OPTIONS_INVALID","leaked_surfaces":["parent_stdout","result.json"]}
```

The exact raw prompt canary therefore survives in the final machine stdout and durable `result.json`. This violates the R3 requirement covering stderr/events/live-status/command/node/run/**result** metadata.

Required repair: sanitize or structurally suppress caller-controlled invalid values in every public/durable error, then add a regression that scans all named surfaces—not merely valid task/role labels.

## Blocking finding 2 — coherent hand-authored provenance is accepted

`codex_runner.mjs:301-370` verifies that declared compiler/router/spec paths exist and their bytes match declared SHA values. It does not validate that the source spec is a valid `codexchild.routing-spec.v1` document or that the claimed router is executable/actually usable. A coherent hand-authored plan with the real compiler bytes, a fake non-executable router, an invalid source spec, and self-consistent forged recommendation was accepted and executed.

Independent reproduction:

```json
{"probe":"forged_provenance","exit":0,"ok":true,"child_calls_delta":1,"router_executable":false,"source_spec_schema_valid":false}
```

Required repair: define the honest same-UID boundary precisely and fail before child execution on invalid source-spec schema and unusable/unknown router source. If stronger “compiler actually produced this plan” proof is required, design an explicit attestation/replay contract rather than claiming that byte rehash alone proves generation lineage.

## Blocking finding 3 — nested dynamic issuance escapes terminal settlement

`codex_runner.mjs:956-975` snapshots `issuedAgentCalls.map(...)` once. A consumed child can issue another consumed child while that snapshot settles, and the second can issue a third after terminal success. `run_end` is written before later node events.

Independent reproduction:

```json
{"probe":"nested_dynamic_issuance","exit":0,"ok":true,"run_status":"success","live_status":"success","events":["run_start","node_queued","node_start","node_end","node_queued","node_start","run_end","node_end","node_queued","node_start","node_end"],"run_end_index":6,"last_event":"node_end","node_states":["success","success","success"]}
```

Required repair: settle to quiescence/generation stability, ensuring no new issued call can appear after terminal `run_end`; add nested dynamic success/failure regressions and require the terminal event to remain last.

## Correct current classification

- v0.3.0 AlphaVaults packet: `HISTORICAL_SUPERSEDED_NOT_CURRENT_ACCEPTANCE`.
- v0.3.1 repair receipt: `READY_FOR_INDEPENDENT_REVIEW` producer claim, superseded by independent review evidence.
- Current verdict: `REJECT_BLOCKERS_REMAIN`.
- Canonical local install remains v0.3.0 and must not be presented as the repaired current implementation.
- Commit/push/PR: no v0.3.1 commit, push, remote branch, or PR.

## Next action

A single repair producer should first add RED regressions for the exact three variants above, apply bounded fixes, rerun targeted/full/clean-archive tests and no-secret scans, then submit exact new bytes to a fresh independent review. Only after a countable PASS should the plugin be reinstalled, a new AlphaVaults compression packet be generated, and maintainer permission/push/PR work resume.

raw_secret_recorded: `false`
