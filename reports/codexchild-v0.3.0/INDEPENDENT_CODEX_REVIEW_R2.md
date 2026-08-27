## Findings

- **Medium — blocking:** `runnerVersion` is absent from the node resume signature. [codex_runner.mjs](/Users/gimsuyeong/Developer/graph-run-worktrees/codex-native-runtime-20260824/plugins/graph-run/skills/graph-run/scripts/codex_runner.mjs:557) binds `runnerHash`, model-plan hash, model, and effort, but not `context.runnerVersion`. Run metadata, run-start events, and parent stdout contain both fields. The test also asserts only signature `runnerHash` at [test_codex_runner.py](/Users/gimsuyeong/Developer/graph-run-worktrees/codex-native-runtime-20260824/tests/test_codex_runner.py:484). Although the hash already provides functional cache invalidation, the explicit acceptance condition requires `runnerVersion` and `runnerHash` in the node signature. Adding it will change the runner hash, so authoritative smoke receipts must then be regenerated.

No additional High or Low findings.

## Acceptance matrix

| Requirement | Result | Independent evidence |
|---|---|---|
| Axis-matched requested/observed status | PASS | Per-axis logic; both asymmetric directions expect `partially_observed` |
| Prototype-name model-plan lookup | PASS | `Object.hasOwn(..., name)`; `toString` regression rejects before child execution |
| Runner binding across required surfaces | **FAIL** | Both fields in metadata/events/stdout; node signature lacks `runnerVersion` |
| External-router immutable plan | PASS | Router source/SHA captured; runner consumes plan without routing policy |
| No static policy duplicate | PASS | README contains axis examples, not model-selection mappings |
| Authoritative smoke manifest | PASS | Authoritative/superseded runs explicit; runner, plan, and receipt hashes match |
| Parent stdout/stderr receipt | PASS | Both stdout captures are exactly one valid JSON line; stderr contains safe Live View |
| Full-suite receipt | PASS | Output SHA matches; 8 Python blocks total 62 tests; Node block and `ALL TESTS PASS` present |
| Exact resume hit | PASS | First `miss=1`; resume `hit=1`; signatures and source node/run match exactly |
| Prompt/result absent from live surfaces | PASS | Exact prompt and raw last-message absent from stderr, events, and live status |
| Append-only events / atomic status | PASS | Contiguous sequences, newline-terminated events, no residual status temp files |
| Node `vm` trust boundary | PASS | Explicitly documented as non-security sandbox for approved local workflows |

## Residual nonblocking caveats

- This evaluator’s read-only sandbox has no writable temporary directory, so the complete suite could not be rerun here. The stored receipt was independently hash-checked and counted; 14 non-temp Python tests, Node blocks, syntax checks, and `git diff --check` passed locally.
- The authoritative provider smoke did not report resolved model/effort, so `requested_not_verified` remains the correct honest status.

VERDICT: REJECT