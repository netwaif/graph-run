#!/usr/bin/env python3
"""Freeze the CodexChild v0.3.1 R4 MultiAgent review packet."""

import hashlib
import json
import shutil
import subprocess
from pathlib import Path


WORKTREE = Path(__file__).resolve().parents[2]
TASK = Path("/Users/gimsuyeong/Developer/VibeCoding/tasks/20260824-remaining-work-graph-goal")
SOURCE = TASK / "sources/v031-r4"
REPORT = WORKTREE / "reports/codexchild-v0.3.1"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def main():
    if SOURCE.exists():
        raise SystemExit(f"refusing to overwrite existing packet: {SOURCE}")
    tree = SOURCE / "current-tree"
    evidence = SOURCE / "evidence"
    tree.mkdir(parents=True)
    evidence.mkdir(parents=True)

    clean = json.loads((REPORT / "CLEAN_ARCHIVE_R4_RECEIPT.json").read_text())
    selected = [Path(value) for value in clean["overlay_paths"]]
    for relative in selected:
        source = WORKTREE / relative
        destination = tree / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)

    diff = subprocess.run(
        ["git", "diff", "--binary"], cwd=WORKTREE, capture_output=True, check=True
    ).stdout
    (SOURCE / "current-diff.patch").write_bytes(diff)

    evidence_sources = {
        "VERIFICATION_R4_RECEIPT.json": REPORT / "VERIFICATION_R4_RECEIPT.json",
        "CLEAN_ARCHIVE_R4_RECEIPT.json": REPORT / "CLEAN_ARCHIVE_R4_RECEIPT.json",
        "SMOKE_R4_RECEIPT.json": REPORT / "smoke-r4/SMOKE_R4_RECEIPT.json",
        "SECURITY_R4_RECEIPT.json": REPORT / "SECURITY_R4_RECEIPT.json",
        "AGY_R3_PASS.md": TASK / "workers/agy-compat/result-v031-r3.md",
        "GROK_R3_REJECT.md": TASK / "workers/grok-adversarial/result-v031-r3.md",
    }
    for name, source in evidence_sources.items():
        shutil.copy2(source, evidence / name)

    files = [
        {
            "path": relative.as_posix(),
            "sha256": sha256(WORKTREE / relative),
            "bytes": (WORKTREE / relative).stat().st_size,
        }
        for relative in sorted(selected)
    ]
    proof = TASK / "sources/source-access-proof.txt"
    manifest = {
        "schema_version": "graph-run.v031-r4-review-source.v1",
        "base_commit": subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=WORKTREE, capture_output=True, text=True, check=True
        ).stdout.strip(),
        "branch": subprocess.run(
            ["git", "branch", "--show-current"], cwd=WORKTREE, capture_output=True, text=True, check=True
        ).stdout.strip(),
        "tracked_diff_sha256": hashlib.sha256(diff).hexdigest(),
        "files": files,
        "file_count": len(files),
        "runner_sha256": sha256(WORKTREE / "plugins/graph-run/skills/graph-run/scripts/codex_runner.mjs"),
        "compiler_sha256": sha256(WORKTREE / "plugins/graph-run/skills/graph-run/scripts/codex_model_plan.py"),
        "verification_receipt_sha256": sha256(evidence / "VERIFICATION_R4_RECEIPT.json"),
        "clean_archive_receipt_sha256": sha256(evidence / "CLEAN_ARCHIVE_R4_RECEIPT.json"),
        "smoke_receipt_sha256": sha256(evidence / "SMOKE_R4_RECEIPT.json"),
        "security_receipt_sha256": sha256(evidence / "SECURITY_R4_RECEIPT.json"),
        "agy_r3_result_sha256": sha256(evidence / "AGY_R3_PASS.md"),
        "grok_r3_result_sha256": sha256(evidence / "GROK_R3_REJECT.md"),
        "source_access_proof_sha256": sha256(proof),
        "source_access_proof_path": "sources/source-access-proof.txt",
    }
    manifest_path = SOURCE / "REVIEW_SOURCE_MANIFEST.json"
    write(manifest_path, json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    manifest_hash = sha256(manifest_path)

    packet = f"""# graph-run CodexChild v0.3.1 R4 Final Review Packet

status: `FROZEN_FOR_MULTIAGENT_REVIEW`
base_head: `{manifest['base_commit']}`
diff_sha256: `{manifest['tracked_diff_sha256']}`
source_manifest_sha256: `{manifest_hash}`

## Review authority

Review exact bytes under `current-tree/`; the baseline clone does not contain the dirty v0.3.1 repair. Gemini and Grok are read-only evaluators. A PASS is countable only with independent envelope verification and proof commit.

## R3 result and R4 delta

- R3 Gemini compatibility verdict: PASS.
- R3 Grok adversarial verdict: REJECT. The valid reproduced blocker was deferred `agent()` issuance after `parallel()` added multiple Promise microtasks; the old settle loop could publish `run_end` before the late node. The simple `Promise.resolve()` and nested-Promise variants already passed, but the class-level terminal ordering defect was real.
- R4 uses RED→GREEN runtime tests. It drains issued calls through the next event-loop turn until the issued-call count is stable, latches `agent()` before terminal output, and converts workflow-scope unhandled Promise callback failures to fixed `AGENT_CALLBACK_FAILED` without retaining raw rejection reasons.

## Required blocker closures

1. **Deferred issuance and terminal ordering**
   - `Promise.resolve`, `parallel`, and nested-Promise callback variants all issue and finish the late child before terminal state.
   - Success events end with `run_end(status=success)` and include both nodes.
   - A deferred late-child failure produces durable `AGENT_CALLBACK_FAILED`, `node_failed` before `run_end(status=failed)`, failed `result.json`, and one-line parent JSON.
   - After stable settlement, `agent()` is latched and must reject with `AGENT_CALLS_CLOSED` before `node_queued`.

2. **Prior R3 blockers remain closed**
   - Invalid caller values never echo the raw prompt on public/durable surfaces.
   - Compiler/router/spec/recommendation bytes and bounded replay are required before child spawn; the boundary remains same-UID reproducibility, not cryptographic provenance.
   - Unconsumed calls still fail as `AGENT_RESULT_UNCONSUMED`; handled `parallel()` failures remain `null`.

3. **Compatibility and evidence**
   - Claude native `Workflow(...)`, pipeline, requested/observed evidence, exact resume, and Node `vm` trust-boundary wording remain intact.
   - Child and replay spawns use argument arrays with `shell:false`.
   - Tests must prove runtime behavior, not source-string presence alone.

## Supplied evidence

- 81 Python tests + Node blocks: PASS.
- R4 targeted repair file: 17 tests PASS, including three deferred-success variants and one durable deferred-failure variant.
- Exact clean archive: 39 files, 15 overlays, zero mismatches; manifest `{clean['source_manifest_sha256']}`.
- Actual provider read-only first run `gr_20260825025806609_ec0cd0d6`: PASS, misses=1.
- Exact resume `gr_20260825025812215_8fdfcfb2`: PASS, hits=1/misses=0, node_activity=0.
- Added-line and 31-artifact security scan: zero credential/private-key/Bearer/cloud-key hits; `shell:true` zero; raw rejection storage zero.
- Evidence files are under `evidence/` and SHA-bound by `REVIEW_SOURCE_MANIFEST.json`.

## Verdict contract

Return PASS only if no blocking gap remains. Reproduce the R3 `parallel()` extra-tick scenario from current bytes or an equally strong variant before accepting terminal-last. Nonblocking caveats must be explicit.
"""
    packet_path = SOURCE / "GRAPH_RUN_V031_R4_REVIEW_PACKET.md"
    write(packet_path, packet)
    print(json.dumps({
        "source": str(SOURCE),
        "files": len(files),
        "diff_sha256": manifest["tracked_diff_sha256"],
        "manifest_sha256": manifest_hash,
        "packet_sha256": sha256(packet_path),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
