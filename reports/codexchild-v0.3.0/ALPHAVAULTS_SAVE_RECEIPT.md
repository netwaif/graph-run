# AlphaVaults Save Receipt — CodexChild v0.3.0 Compression

status: `PASS_WITH_LINT_ZERO_SCOPE_CAVEAT`  
recorded_at: `2026-08-25T09:03:32+0900`

## Durable write

- Packet id: `GRAPH-RUN-CODEXCHILD-V030-COMPRESSION-20260825`
- Local task/worktree/av-report packet SHA: `094539f51571b1542a5faec9d1c550e6eccda3202c9b56e7d066fa65c06d1bfb`
- Remote page: `/home/sudol/alphavaults/wiki/control-tower/2026-08-25-codexchild-v030-compression.md`
- Remote page SHA: `094539f51571b1542a5faec9d1c550e6eccda3202c9b56e7d066fa65c06d1bfb`
- Bytes: `7978`
- Prestate: absent; new page created atomically; source/page byte parity PASS.
- Local packet no-secret scan: 0 hits. SHA parity proves the remote page is the same bytes.

## Ingest and retrieval

- Narrow incremental ingest path: `/home/sudol/alphavaults/wiki/control-tower`
- Result: changed `1`, nodes `72`, edges `62`, communities `12`, wiki pages `13`, index docs reported `2`.
- Status: graph `72/62`, communities `12`, wiki pages `13`, search documents `13`, updated `2026-08-25 09:02:37`.
- Query: `GRAPH-RUN-CODEXCHILD-V030-COMPRESSION-20260825`, hybrid mode.
- Rank 1: `CodexChild v0.3.0 Compression Packet & Continuation handles`, score `30.99`.
- Graph context: PASS. Wiki context: PASS. Exact remote page path returned: PASS.

## Lint caveat

`alphavaults lint` returned exit 0 but reported zero pages/nodes for both narrow and wiki-root paths. Classify as `LINT_ZERO_SCOPE_NOT_COUNTED`; it is not integrity proof and does not weaken the independently proven save/hash/ingest/query round-trip.

## Cleanup and rollback

- Windows staging packet removed: PASS.
- Windows staging script removed: PASS.
- Rollback: remove exactly the new page, then rerun incremental ingest on `control-tower`. No pre-existing page was overwritten.
