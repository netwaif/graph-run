#!/usr/bin/env python3
"""Capture and verify final CodexChild v0.3.0 parent channels."""

import hashlib
import json
import subprocess
from pathlib import Path


SMOKE = Path(__file__).resolve().parent
ROOT = SMOKE.parents[2]
RUNNER = ROOT / "plugins/graph-run/skills/graph-run/scripts/codex_runner.mjs"
STATE = SMOKE / "state"
PLAN = SMOKE / "model-plan.json"
WORKFLOW = SMOKE / "workflow.js"
ARGS = SMOKE / "args.json"
CODEX_HOME = Path.home() / ".codex"
PROMPT_FRAGMENT = "Return one JSON object"
RESULT_MARKER = "CODEXCHILD_V030_PROVIDER_SMOKE_OK"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(resume_from=None):
    command = [
        "node",
        str(RUNNER),
        "--script",
        str(WORKFLOW),
        "--cwd",
        str(ROOT),
        "--args-file",
        str(ARGS),
        "--state-dir",
        str(STATE),
        "--sandbox",
        "read-only",
        "--model-plan",
        str(PLAN),
        "--codex-home",
        str(CODEX_HOME),
    ]
    if resume_from:
        command.extend(("--resume-from", resume_from))
    completed = subprocess.run(command, capture_output=True, text=True, shell=False)
    stdout_lines = [line for line in completed.stdout.splitlines() if line.strip()]
    if completed.returncode != 0:
        raise SystemExit(f"runner failed: {completed.returncode}")
    if len(stdout_lines) != 1:
        raise SystemExit(f"stdout line contract failed: {len(stdout_lines)}")
    payload = json.loads(stdout_lines[0])
    if payload.get("ok") is not True:
        raise SystemExit("runner payload is not ok")
    if payload.get("result", {}).get("value", {}).get("marker") != RESULT_MARKER:
        raise SystemExit("result marker mismatch")
    if "CodexChild Run" not in completed.stderr or "Read-only provider smoke" not in completed.stderr:
        raise SystemExit("stderr Live View contract failed")
    if PROMPT_FRAGMENT in completed.stderr or RESULT_MARKER in completed.stderr:
        raise SystemExit("stderr leaked prompt or result")
    return completed, payload


def main():
    first_completed, first = run()
    resume_completed, resume = run(first["runId"])
    if first.get("cache") != {"hits": 0, "misses": 1}:
        raise SystemExit("first run cache contract failed")
    if resume.get("cache") != {"hits": 1, "misses": 0}:
        raise SystemExit("resume cache contract failed")

    channel_files = {
        "first_stdout": SMOKE / "parent-first.stdout.jsonl",
        "first_stderr": SMOKE / "parent-first.stderr.txt",
        "resume_stdout": SMOKE / "parent-resume.stdout.jsonl",
        "resume_stderr": SMOKE / "parent-resume.stderr.txt",
    }
    channel_files["first_stdout"].write_text(first_completed.stdout)
    channel_files["first_stderr"].write_text(first_completed.stderr)
    channel_files["resume_stdout"].write_text(resume_completed.stdout)
    channel_files["resume_stderr"].write_text(resume_completed.stderr)

    first_run = Path(first["runDir"])
    resume_run = Path(resume["runDir"])
    runner_hash = sha256(RUNNER)
    first_meta = json.loads((first_run / "run.json").read_text())
    resume_meta = json.loads((resume_run / "run.json").read_text())
    if first_meta.get("runnerHash") != runner_hash or resume_meta.get("runnerHash") != runner_hash:
        raise SystemExit("runner source hash binding failed")
    if first_meta.get("runnerVersion") != "0.3.0" or resume_meta.get("runnerVersion") != "0.3.0":
        raise SystemExit("runner version binding failed")

    receipt = {
        "schema_version": "codexchild.parent-channel-receipt.v1",
        "status": "PASS",
        "runner_version": "0.3.0",
        "runner_sha256": runner_hash,
        "model_plan_sha256": sha256(PLAN),
        "workflow_sha256": sha256(WORKFLOW),
        "args_sha256": sha256(ARGS),
        "first_run_id": first["runId"],
        "resume_run_id": resume["runId"],
        "first_cache": first["cache"],
        "resume_cache": resume["cache"],
        "stdout_single_json_line": True,
        "stderr_live_view": True,
        "stderr_prompt_and_result_leak": False,
        "observation_status": json.loads(next((first_run / "nodes").glob("node-*.json")).read_text())[
            "observation_status"
        ],
        "channels": {
            name: {"path": str(path), "sha256": sha256(path)}
            for name, path in channel_files.items()
        },
    }
    receipt_path = SMOKE / "PARENT_CHANNEL_RECEIPT.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")

    all_runs = sorted(path.name for path in (STATE / "runs").iterdir() if path.is_dir())
    manifest = {
        "schema_version": "codexchild.smoke-manifest.v1",
        "status": "PASS",
        "authoritative": {
            "first_run_id": first["runId"],
            "resume_run_id": resume["runId"],
            "parent_channel_receipt": str(receipt_path),
            "parent_channel_receipt_sha256": sha256(receipt_path),
        },
        "superseded_run_ids": [
            run_id for run_id in all_runs if run_id not in {first["runId"], resume["runId"]}
        ],
        "runner_version": "0.3.0",
        "runner_sha256": runner_hash,
        "model_plan_sha256": sha256(PLAN),
    }
    manifest_path = SMOKE / "SMOKE_MANIFEST.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "ok": True,
        "first_run_id": first["runId"],
        "resume_run_id": resume["runId"],
        "receipt": str(receipt_path),
        "manifest": str(manifest_path),
    }))


if __name__ == "__main__":
    main()
