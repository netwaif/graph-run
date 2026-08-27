#!/usr/bin/env python3
"""Run and verify the CodexChild v0.3.1 R4 provider smoke."""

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
MARKER = "CODEXCHILD_V031_R4_PROVIDER_SMOKE_OK"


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
        str(Path.home() / ".codex"),
    ]
    if resume_from:
        command.extend(("--resume-from", resume_from))
    completed = subprocess.run(command, capture_output=True, text=True, shell=False)
    lines = [line for line in completed.stdout.splitlines() if line.strip()]
    if completed.returncode != 0:
        raise SystemExit(f"runner failed with exit {completed.returncode}")
    if len(lines) != 1:
        raise SystemExit(f"parent stdout line count was {len(lines)}, expected 1")
    payload = json.loads(lines[0])
    if payload.get("ok") is not True:
        raise SystemExit("runner payload was not ok")
    if payload.get("result", {}).get("value") != {"marker": MARKER, "pass": True}:
        raise SystemExit("provider result marker mismatch")
    if "CodexChild Run" not in completed.stderr or "Read-only provider smoke" not in completed.stderr:
        raise SystemExit("stderr Live View contract failed")
    if "Return one JSON object" in completed.stderr or MARKER in completed.stderr:
        raise SystemExit("stderr leaked prompt or result")
    return completed, payload


def inspect_run(payload):
    run_dir = Path(payload["runDir"])
    run = json.loads((run_dir / "run.json").read_text())
    result = json.loads((run_dir / "result.json").read_text())
    node = json.loads(next((run_dir / "nodes").glob("node-*.json")).read_text())
    events = [json.loads(line) for line in (run_dir / "events.jsonl").read_text().splitlines()]
    if result.get("ok") is not True or events[-1].get("event") != "run_end":
        raise SystemExit("durable terminal contract failed")
    return {
        "run_id": payload["runId"],
        "cache": payload["cache"],
        "runner_version": run["runnerVersion"],
        "runner_hash": run["runnerHash"],
        "model_plan_hash": run["modelPlanHash"],
        "model_requested": node["model_requested"],
        "effort_requested": node["effort_requested"],
        "model_observed": node["model_observed"],
        "effort_observed": node["effort_observed"],
        "observation_status": node["observation_status"],
        "events": [event["event"] for event in events],
        "node_activity_count": sum(event["event"] == "node_activity" for event in events),
    }


def main():
    first_completed, first_payload = run()
    resume_completed, resume_payload = run(first_payload["runId"])
    first = inspect_run(first_payload)
    resume = inspect_run(resume_payload)
    if first["cache"] != {"hits": 0, "misses": 1}:
        raise SystemExit("first-run cache contract failed")
    if resume["cache"] != {"hits": 1, "misses": 0} or resume["node_activity_count"] != 0:
        raise SystemExit("exact-resume cache contract failed")
    runner_hash = sha256(RUNNER)
    if first["runner_hash"] != runner_hash or resume["runner_hash"] != runner_hash:
        raise SystemExit("runner hash binding failed")
    channel_files = {
        "first_stdout": SMOKE / "parent-stdout-first.txt",
        "first_stderr": SMOKE / "parent-stderr-first.txt",
        "resume_stdout": SMOKE / "parent-stdout-resume.txt",
        "resume_stderr": SMOKE / "parent-stderr-resume.txt",
    }
    channel_files["first_stdout"].write_text(first_completed.stdout)
    channel_files["first_stderr"].write_text(first_completed.stderr)
    channel_files["resume_stdout"].write_text(resume_completed.stdout)
    channel_files["resume_stderr"].write_text(resume_completed.stderr)
    receipt = {
        "schema_version": "codexchild.v031-r4-smoke-receipt.v1",
        "status": "PASS",
        "runner_sha256": runner_hash,
        "plan_sha256": sha256(PLAN),
        "routing_spec_sha256": sha256(SMOKE / "routing-spec.json"),
        "workflow_sha256": sha256(WORKFLOW),
        "args_sha256": sha256(ARGS),
        "first": first,
        "resume": resume,
        "parent_channels": {
            name: {"path": str(path), "sha256": sha256(path)}
            for name, path in channel_files.items()
        },
        "sandbox": "read-only",
        "external_side_effect": False,
        "raw_secret_recorded": False,
    }
    receipt_path = SMOKE / "SMOKE_R4_RECEIPT.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "ok": True,
        "first_run_id": first["run_id"],
        "resume_run_id": resume["run_id"],
        "receipt": str(receipt_path),
        "receipt_sha256": sha256(receipt_path),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
