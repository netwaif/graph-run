# AlphaVaults Save Receipt — CodexChild v0.3.1 Compression

status: `PASS_WITH_LINT_ZERO_SCOPE_CAVEAT`  
recorded_at: `2026-08-25T12:39:11+0900`  
compression_ready: `true`

## Durable write

- Packet id: `GRAPH-RUN-CODEXCHILD-V031-COMPRESSION-20260825`
- Task/worktree/av-report packet SHA256: `6ca2096b438960c3b043997231e3225f336b766fbb47af1af18ff7997ca423fc`
- Bytes: `8792`
- Local parity: 5 paths, exact bytes PASS.
- Local packet no-secret scan: credential/private-key/Bearer/cloud-key hits `0`.
- A8 page: `/home/sudol/alphavaults/wiki/control-tower/2026-08-25-codexchild-v031-compression.md`
- A8 page SHA256: `6ca2096b438960c3b043997231e3225f336b766fbb47af1af18ff7997ca423fc`
- A8 page bytes: `8792`
- Prestate: absent; page created atomically; source/page byte parity PASS.

## Ingest and retrieval

- Incremental ingest path: `/home/sudol/alphavaults/wiki/control-tower`
- Ingest result: changed `1`, nodes `91`, edges `81`, communities `13`, `wiki_pages=14`, `index_docs=2`.
- Global status after ingest: graph `91/81`, communities `13`, wiki pages `16`, search documents `16`, updated `2026-08-25 12:36:38`.
- Broad packet-id query returned the new page at rank 2, only `0.04` below the older remaining-work compression page; this is preserved rather than hidden.
- Exact unique-title query `scope exact completion layer`: rank 1, score `45.88`.
- Rank-1 page path: `/home/sudol/alphavaults/wiki/control-tower/2026-08-25-codexchild-v031-compression.md`.
- Graph context and wiki context both returned the v0.3.1 page and its sections.

## Lint caveat

`alphavaults lint /home/sudol/alphavaults/wiki/control-tower` returned exit `0` but reported zero pages/nodes. Classify as `LINT_ZERO_SCOPE_NOT_COUNTED`; it is not integrity proof and does not weaken the separately verified write/hash/ingest/query round-trip.

## Cleanup and mirror posture

- Windows staging packet removed: PASS.
- Windows staging scripts removed: PASS.
- Staging absence readback: `STAGING_CLEAN=true`.
- Active local Obsidian `Knot/raw` contains no existing graph-run or CodexChild source note. No related raw-folder mirror was created; this is a deliberate exclusion, not a propagation claim.
- Raw secret recorded: false.

## Evidence

- Save output: `~/av-reports/2026-08-25T12-33-29+0900-codexchild-v031-r4/A8_SAVE_OUTPUT.txt` SHA256 `3981747e053834a4bf903c4dec40dc523243606f8549622251de349c98bbca3a`
- Final rank-1 readback: `~/av-reports/2026-08-25T12-33-29+0900-codexchild-v031-r4/A8_READBACK_OUTPUT_3.txt` SHA256 `00c69dee634e706838f69214ba064d877d38caa7a2f17fa21808c529478a2ce6`

Rollback: remove exactly the new v0.3.1 page, then rerun incremental ingest on `control-tower`. The historical v0.3.0 and v0.3.1 errata pages remain untouched.
