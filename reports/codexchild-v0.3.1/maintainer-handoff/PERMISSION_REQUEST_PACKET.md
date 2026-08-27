# CodexChild v0.3.1 Maintainer Permission / Apply Packet

## Request

Please grant GitHub account `Gforce10-design` write/push permission to `netwaif/graph-run` so the verified branch `codex/codex-native-runtime-20260824` can be pushed and opened as a pull request to `master`.

Requested scope is only normal branch push and PR creation. No force push, history rewrite, merge, release, or mainline mutation is requested.

## Current verified state

- Repository: `https://github.com/netwaif/graph-run`
- Base: `origin/master` at `fb6ac07cb0e4c36810b9a8c5476c6d58b700bb1b`
- Local branch tip: `7206d328c41c8e269dced55c69e66c13cc67574b`
- GitHub permission readback for `Gforce10-design`: `pull=true`, `push=false`
- Remote feature branch: absent
- Pull request: not opened
- Fork: not created

Commits, in order:

1. `178e4c7c8dccce1adcddbc7edb082704ccbd6890` — Codex-native graph runtime
2. `c3dc59750024b23919912839b03d15e322686df5` — CodexChild model plans and Live View
3. `7206d328c41c8e269dced55c69e66c13cc67574b` — verified v0.3.1 hardening

## Verification

- 81 Python tests plus Node blocks: `ALL TESTS PASS`
- Exact clean archive: 39 files, 15 overlays, zero mismatches
- Gemini R4 route `route_26298c76038f1923af15bae6`: substantive PASS, independent verification PASS, proof committed
- Grok R4 route `route_da46a26b585df3f5985edeab`: substantive PASS, independent verification PASS, proof committed
- Canonical Codex install: `graph-run@graph-run` 0.3.1, source/cache 16/16 parity
- Installed-cache read-only provider first run and exact resume: PASS
- Static secret/private-key/Bearer/cloud-key/shell scan: zero hits
- Fresh `master` clone + `git am` of all three patches: final tree `e05cd11de892cc8998b93e0a814af0ad7faa769d` exactly matches `7206d32` and all 81 Python tests + Node blocks PASS. Commit IDs are expected to differ because `git am` creates new committer metadata.

## Portable apply options

### Bundle

```text
git bundle verify graph-run-codexchild-v031.bundle
git fetch graph-run-codexchild-v031.bundle refs/heads/codex/codex-native-runtime-20260824:refs/heads/codex/codex-native-runtime-20260824
```

### Patches

Apply `0001`, `0002`, and `0003` in order with the repository's normal `git am` workflow.

## Artifact hashes

- `0001-feat-add-Codex-native-graph-runtime.patch`: `e6c65016c16f61743f2ca3b7bc4e1f1a2a554221b386642ba435a75421d10ef5`
- `0002-feat-add-CodexChild-model-plans-and-live-view.patch`: `6a3d30f7f81f530be77b2719a9c4af76f798ad1b0fd330085092bbe81df938c5`
- `0003-verified-feat-harden-CodexChild-v0.3.1.patch`: `5c8a172c386a589deff38f68f0a9d274872706e7f093ca3db9ddc65bc1626ed1`
- `graph-run-codexchild-v031.bundle`: `bbe23ad0dc2d65418ddd58567baa31ae8a30d992108266bd376b8a1f9715b797`
- `COMMITS.txt`: `76258bb452567a0a7575f2eb1d8aca07a0f3c1c0c7f145bebd984d22c12467ca`
- `MAINTAINER_HANDOFF_VERIFY.json`: `702e7cb520ecf83c076480da754cb1c6dba502fcd778630b94c3d41ba9a16606`
- `FRESH_APPLY_TEST_OUTPUT.txt`: `e6641bac836f15b97ac192d42f93cc52c09d8020e9d6f5969e6f02c55af74176`

No credentials, tokens, provider transcripts, or raw private child output are included.
