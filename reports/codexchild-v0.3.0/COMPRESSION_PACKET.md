# CodexChild v0.3.0 Compression Packet

packet_id: `GRAPH-RUN-CODEXCHILD-V030-COMPRESSION-20260825`
created_at: `2026-08-25T08:57:55+0900`
status: `CODEXCHILD_V030_COMMITTED_LOCAL_PUSH_PERMISSION_BLOCKED_COMPRESSION_READY`
compression_ready: `true`
parent_mission_status: `OPEN_RECOVERY_NOT_COMPLETE`
canonical_alpha_workflow: `2.4.43 / 24a9c47c4cd500f22efbd964e8692f11c2aa38407437a16ab84bdca5fa56d2d8`

## Objective

Extend the existing non-fork `netwaif/graph-run` plugin with a Codex-native graph execution path named **CodexChild**, preserving Claude Code's native `Workflow(...)` route while adding external-router model planning, transparent node status/model/effort, durable events/status, and exact resume.

## Final implementation state

- Repository: `https://github.com/netwaif/graph-run` (`isFork=false`, `parent=null`).
- Local repo: `/Users/gimsuyeong/Developer/graph-run`.
- Worktree: `/Users/gimsuyeong/Developer/graph-run-worktrees/codex-native-runtime-20260824`.
- Branch: `codex/codex-native-runtime-20260824`.
- Base: `fb6ac07cb0e4c36810b9a8c5476c6d58b700bb1b` (`master` / `origin/master`).
- Codex runtime commit: `178e4c7c8dccce1adcddbc7edb082704ccbd6890`.
- CodexChild v0.3 commit: `c3dc59750024b23919912839b03d15e322686df5`.
- Source working tree: committed source is clean; only untracked local `reports/` remain.
- Push: attempted, failed HTTP 403.
- Remote branch: absent.
- PR: not created.
- Fork: not created.
- Permission blocker: active account `Gforce10-design` has pull but no push permission to the original repository. Maintainer permission is required before branch push/PR.

## Delivered capability

1. `codex_model_plan.py` invokes the existing `cross-vendor-model-effort-router` and atomically compiles immutable model plans without copying routing heuristics into graph-run.
2. `codex_runner.mjs` binds safe node `name/task/role`, requested model/effort, schema, and phase to shell-free ephemeral Codex children.
3. Resume signature v3 binds runner version/hash, model-plan hash, requested model/effort, prompt/schema/cwd/sandbox/args/script.
4. stderr Live View separates `MODEL_REQ`, `EFFORT_REQ`, `MODEL_OBS`, `EFFORT_OBS`, and `OBS_STATUS`.
5. Evidence semantics are fail-closed: missing requested axis=`requested_not_verified`; complete unequal observation=`observed_mismatch`; complete exact match=`observed`.
6. Automation receives append-only `codexchild.events.v1`; current status is same-directory atomic `codexchild.live-status.v1`; final stdout remains exactly one JSON line.
7. Raw prompt and child text do not enter Live View, events, live status, or redacted command metadata.
8. Claude Code retains its native `Workflow(...)` behavior. Node `vm` is explicitly documented as not a security sandbox.

## Verification

- Exact clean `git archive HEAD`: 63 Python tests + Node blocks, `ALL TESTS PASS`.
- Worktree full suite: same PASS.
- `git diff --check`: PASS.
- Added-line secret/security scan: 0 hits.
- Commit file hashes vs reviewed source manifest: 14/14 PASS.
- Runner SHA-256: `d15451cb6be4718aab0658b871f74fea1c1abd5c59c010300087fc6cced481c2`.
- Compiler SHA-256: `d13d9e9c7490a689e2f7167caeb1fb5484d31c157d1d3f0d4b1e9ac20db06833`.
- Plugin tree: 17 files, SHA-256 `95c094e79e3063967716199d6673ab8e828cdc162795b831ebe6f4159e7107b4`.
- Model plan SHA-256: `552bf41b35bac9f10ad639df2b93ff3ab9832a53826c681ae48aa172289e9bd9`.
- Source provider first run: `gr_20260824172706360_5b730fd4`, PASS, cache miss 1.
- Source exact resume: `gr_20260824172709955_a664c03d`, cache hit 1, provider activity 0.
- Installed-cache run: `gr_20260824172745226_e0a93fae`, PASS.
- Installed-cache resume: `gr_20260824172757953_2ace1eec`, cache hit 1.
- Canonical plugin: `graph-run@graph-run` v0.3.0 installed/enabled under `/Users/gimsuyeong/.codex/plugins/cache/graph-run/graph-run/0.3.0`; source/cache 17/17 byte parity PASS.

## Owner-selected MultiAgent final review

Claude was excluded. Prior generic Codex review is historical and not final authority.

- Gemini `agy-compat` EVALUATOR R2: route `route_e85ab85d4d5cb6f6ee609bc9`, PASS, Blocking Gaps=None. Verification SHA `185db6bb9cf6b8ae72f3e4e19882e87b0a8675dc3281ff2c68fc08537a47faaa`; proof commit SHA `a19a687488ec7d3336c60bc28a41c3524703e83aa27ffc34a0aaa31036cbd142`.
- Grok `grok-adversarial` RED_TEAM R2: route `route_f2ee7c0530c88c57d3a5506c`, PASS, Exploitable Findings=None, Required Fixes=None. Verification SHA `8a75c546546c7b14fbb19bf84c1efe693622915dde80d87b537bccdd2c0724a8`; proof commit SHA `1afb393753b8c8d879bb05a9f5c12046dae482162b3c939bb97c9b030bda46ae`.
- Both R2 routes: response contract PASS, source challenge PASS, OS confinement PASS, rejected artifact absent, `COMMIT_MARKER_LAST_V1` published.
- Fan-in receipt: `/Users/gimsuyeong/Developer/VibeCoding/tasks/20260824-remaining-work-graph-goal/artifacts/MULTIAGENT_FANIN_V030_R2.json` SHA `ae3b64285d6b5e4f5a446e66c7af0177e7dfda738bf73f044e4c3305e451433e`.
- Grok R1 was noncountable due `READONLY_VIEW_CHALLENGE_UNANSWERED`; its real requested/observed finding was reproduced and fixed with TDD before R2.

## Durable local evidence

- Final report: `/Users/gimsuyeong/Developer/graph-run-worktrees/codex-native-runtime-20260824/reports/codexchild-v0.3.0/FINAL_REPORT.md` SHA `45b04154706f93fba6478dc6461b46bf040a6521ec820900496fb308f95d6136`.
- Maintainer packet: `/Users/gimsuyeong/Developer/graph-run-worktrees/codex-native-runtime-20260824/reports/codexchild-v0.3.0/maintainer-handoff/PERMISSION_REQUEST_PACKET.md` SHA `5a2aa425d944c800e2e4ed2da2107674c65377fbd9e8623a2f761f9b178a202e`.
- Patch 1 SHA: `02127378b01109844d3f2680a068f52dc0a51fb2ee3b81eadb4a51858f8875a6`.
- Patch 2 SHA: `cfc5ca2119c0c8f6070e17704f73fe569281075e64ee618a6c206522147aa9cc`.
- Verified git bundle SHA: `8259afab8e04b88ec9504f5a314130b4057349c5a6f8804b4507296956502768`.
- Rollback backup for canonical install: `/Users/gimsuyeong/.codex/backups/graph-run-v030-2026-08-25T01-28-13+0900/`.

## Residual nonblocking caveats

- `SKILL.md` summary prose is less explicit than README/tool-rules about split req/obs columns; the runtime header is self-describing.
- Only `live-status.json` is rename-atomic; other JSON parse corruption fails closed.
- Operator `--resume-from` may point outside `state-dir/runs`, but cache reuse still requires the full signature.
- Provider events use the latest typed observed value per axis.
- Codex CLI emitted nonblocking stale model-cache/system-skill warnings during provider runs.

## Hard boundaries

- Do not create a fork or bypass repository permissions without a new Owner decision.
- Do not claim push or PR until remote branch and PR URL readback exist.
- Do not expose raw credentials, provider transcripts, cookies, or private sidecars.
- Do not merge/release/deploy automatically.
- Parent graph goal W0~W3/B0~B7 remains open; this packet closes only CodexChild v0.3 implementation/review/install/local-commit preparation.

## First next action

Provide `maintainer-handoff/PERMISSION_REQUEST_PACKET.md` plus the two format-patches or verified bundle to the original maintainer. After write permission is granted, rerun the exact clean-archive suite, push `codex/codex-native-runtime-20260824`, create a same-repository PR to `master`, and verify remote branch/PR/CI readback. If permission is not granted, the maintainer may apply the patches or fetch the bundle directly.

## Continuation handles

- Task plane: `/Users/gimsuyeong/Developer/VibeCoding/tasks/20260824-remaining-work-graph-goal/`.
- Maintainer handoff: `/Users/gimsuyeong/Developer/graph-run-worktrees/codex-native-runtime-20260824/reports/codexchild-v0.3.0/maintainer-handoff/`.
- AlphaVaults target page: `/home/sudol/alphavaults/wiki/control-tower/2026-08-25-codexchild-v030-compression.md`.
- Query key: `GRAPH-RUN-CODEXCHILD-V030-COMPRESSION-20260825`.
- next_executor: `Hermes/Codex after maintainer permission or parent graph-goal resume`.

compression_ready: `true`
raw_secret_recorded: `false`
