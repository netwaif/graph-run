# Matt Pocock / Pocock 6 Activation — CodexChild v0.3.0

- Date: 2026-08-25 KST
- Repository: `/Users/gimsuyeong/Developer/graph-run-worktrees/codex-native-runtime-20260824`
- Branch baseline: `codex/codex-native-runtime-20260824` at `178e4c7c8dccce1adcddbc7edb082704ccbd6890`
- Canonical Alpha Workflow: v2.4.43, SHA-256 `24a9c47c4cd500f22efbd964e8692f11c2aa38407437a16ab84bdca5fa56d2d8`
- Objective: add router-derived immutable model plans, model-aware resume, safe Live View, append-only events, and atomic status to the Codex-native graph runner without changing Claude Code's native Workflow path.

## S1 — Grill Me

Assumptions and risks to test:

1. The open-source runner must not depend on one user's `~/.agents` path; it consumes a precompiled model-plan JSON instead.
2. Raw prompts must never enter the human Live View or command metadata; only explicit `name`, `task`, `role`, and `phase` labels may appear.
3. `model_requested` is not `model_observed`; observation remains `requested_not_verified` unless Codex JSON events prove the resolved model.
4. Changing model or effort must invalidate resume cache.
5. stdout's final one-line JSON contract must remain stable; human display belongs on stderr and automation events in files.
6. Node `vm` remains a trust boundary caveat, not a security sandbox.

## S2 — Ubiquitous Language

- **CodexChild**: the complete Codex-native graph execution capability.
- **CodexChild Runner**: the host executing the Workflow JS dialect.
- **CodexChild Node**: one isolated `agent()` child execution.
- **CodexChild Run**: one durable graph execution.
- **CodexChild Resume**: exact-signature reuse from a prior run.
- **Model plan**: immutable, SHA-bound routing decisions generated before execution.
- **Requested model/effort**: values passed to Codex.
- **Observed model/effort**: values proven by provider/runtime events only.
- **Live View**: safe node labels and status on stderr; never raw prompts.

## S3 — TDD

Use vertical RED → GREEN slices:

1. model-plan validation and child argv binding;
2. model/effort cache invalidation;
3. events and atomic status lifecycle;
4. streaming activity and observation semantics;
5. failure and parallel-node behavior;
6. full offline regression, then bounded real-provider smoke.

Every production behavior requires a failing targeted test first.

## S4 — Deep Modules

Keep one runner interface. The runner validates and consumes an immutable plan, owns lifecycle/events/cache correctness internally, and exposes only compact node options plus CLI flags. Do not duplicate router heuristics in graph-run.

## S5 — Grey Box Delegation

Implementation is a small, context-heavy change to a few files, so direct execution beats delegation overhead. Independent final review will receive the acceptance contract, changed diff, tests, and evidence—not hidden producer reasoning. Producer and evaluator remain distinct.

## S6 — Daily Design Investment

Before editing production code, read the complete v0.2.0 runner/tests/docs and make one bounded real `codex exec --json` probe to ground the event parser. Keep changes surgical and record residual unknowns rather than inventing provider evidence.
