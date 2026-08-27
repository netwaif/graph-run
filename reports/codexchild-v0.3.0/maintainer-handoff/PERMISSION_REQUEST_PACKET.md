# Maintainer Permission / Review Packet — graph-run CodexChild v0.3.0

## Why this packet exists

`netwaif/graph-run` is the original repository (`isFork=false`, `parent=null`). The current GitHub account is `Gforce10-design`, which has `pull=true` and `push=false`; HTTPS push returned HTTP 403. No fork was created and no PR exists.

Please either:

1. grant temporary branch-push permission for `codex/codex-native-runtime-20260824`, after which the contributor can push and open a same-repository PR; or
2. review/apply the portable patch or git bundle in this directory.

## Proposed commits

- `178e4c7c8dccce1adcddbc7edb082704ccbd6890` — `feat: add Codex-native graph runtime`
- `c3dc59750024b23919912839b03d15e322686df5` — `feat: add CodexChild model plans and live view`
- Base: `fb6ac07cb0e4c36810b9a8c5476c6d58b700bb1b` (`master` / `origin/master`)

## Test and review evidence

- Exact clean `git archive HEAD` test: **63 Python tests + Node blocks, ALL TESTS PASS**.
- Worktree full suite: same PASS.
- `git diff --check`: PASS.
- Added-line security scan: 0 hits.
- Commit file hashes match the Gemini/Grok review source manifest 14/14.
- Commit runner SHA equals installed canonical runner SHA: `d15451cb6be4718aab0658b871f74fea1c1abd5c59c010300087fc6cced481c2`.
- Plugin source/cache parity: 17/17 files; tree SHA `95c094e79e3063967716199d6673ab8e828cdc162795b831ebe6f4159e7107b4`.
- Provider run + exact resume PASS on source and installed cache.
- Final file-backed MultiAgent review:
  - Gemini `agy-compat` route `route_e85ab85d4d5cb6f6ee609bc9`: PASS, Blocking Gaps=None, independent verification + `COMMIT_MARKER_LAST_V1`.
  - Grok `grok-adversarial` route `route_f2ee7c0530c88c57d3a5506c`: PASS, Exploitable Findings=None, Required Fixes=None, independent verification + `COMMIT_MARKER_LAST_V1`.
- Fan-in receipt SHA: `ae3b64285d6b5e4f5a446e66c7af0177e7dfda738bf73f044e4c3305e451433e`.

## Portable artifacts

| Artifact | SHA-256 |
|---|---|
| `0001-feat-add-Codex-native-graph-runtime.patch` | `02127378b01109844d3f2680a068f52dc0a51fb2ee3b81eadb4a51858f8875a6` |
| `0002-feat-add-CodexChild-model-plans-and-live-view.patch` | `cfc5ca2119c0c8f6070e17704f73fe569281075e64ee618a6c206522147aa9cc` |
| `graph-run-codexchild-v030.bundle` | `8259afab8e04b88ec9504f5a314130b4057349c5a6f8804b4507296956502768` |

Bundle verification: PASS. It contains HEAD `c3dc597` and requires base `fb6ac07`.

## Apply without granting push permission

```sh
git checkout master
git am 0001-feat-add-Codex-native-graph-runtime.patch \
       0002-feat-add-CodexChild-model-plans-and-live-view.patch
bash tests/run.sh
```

Or inspect/fetch the bundle into a review branch:

```sh
git bundle verify graph-run-codexchild-v030.bundle
git fetch graph-run-codexchild-v030.bundle HEAD:refs/heads/review/codexchild-v030
```

## Scope notes

- Same repository extension, not a forked plugin.
- Claude Code native `Workflow(...)` remains intact.
- Codex gets dependency-free `CodexChild Runner`, external-router immutable model plans, safe Live View, events/status, and source-bound resume.
- No deploy, merge, release, or production/live effect was performed.
