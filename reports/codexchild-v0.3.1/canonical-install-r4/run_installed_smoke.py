#!/usr/bin/env python3
"""Verify canonical Codex graph-run 0.3.1 cache and runtime."""

import hashlib
import json
import os
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
REPORT = Path(__file__).resolve().parent
CACHE = Path.home() / ".codex/plugins/cache/graph-run/graph-run/0.3.1"
SOURCE = ROOT / "plugins/graph-run"
SMOKE_INPUT = ROOT / "reports/codexchild-v0.3.1/smoke-r4"
RUNNER = CACHE / "skills/graph-run/scripts/codex_runner.mjs"
PLAN = REPORT / "model-plan.json"
STATE = REPORT / "state"
MARKER = "CODEXCHILD_V031_R4_PROVIDER_SMOKE_OK"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree(root: Path):
    rows = {}
    for path in root.rglob("*"):
        if not path.is_file() or "__pycache__" in path.parts or path.suffix == ".pyc" or path.name == ".DS_Store":
            continue
        rows[path.relative_to(root).as_posix()] = sha256(path)
    return rows


def run(resume_from=None):
    command = [
        "node", str(RUNNER),
        "--script", str(SMOKE_INPUT / "workflow.js"),
        "--cwd", str(ROOT),
        "--args-file", str(SMOKE_INPUT / "args.json"),
        "--state-dir", str(STATE),
        "--sandbox", "read-only",
        "--model-plan", str(PLAN),
        "--codex-home", str(Path.home() / ".codex"),
    ]
    if resume_from:
        command.extend(("--resume-from", resume_from))
    completed = subprocess.run(command, capture_output=True, text=True, shell=False)
    lines = [line for line in completed.stdout.splitlines() if line.strip()]
    if completed.returncode != 0 or len(lines) != 1:
        raise SystemExit(f"installed runner failed: exit={completed.returncode}, stdout_lines={len(lines)}")
    payload = json.loads(lines[0])
    if payload.get("ok") is not True or payload.get("result", {}).get("value") != {"marker": MARKER, "pass": True}:
        raise SystemExit("installed runner payload mismatch")
    return completed, payload


def inspect(payload):
    run_dir = Path(payload["runDir"])
    metadata = json.loads((run_dir / "run.json").read_text())
    node = json.loads(next((run_dir / "nodes").glob("node-*.json")).read_text())
    events = [json.loads(line) for line in (run_dir / "events.jsonl").read_text().splitlines()]
    if events[-1]["event"] != "run_end":
        raise SystemExit("installed runner terminal event is not last")
    return {
        "run_id": payload["runId"],
        "cache": payload["cache"],
        "runner_version": metadata["runnerVersion"],
        "runner_hash": metadata["runnerHash"],
        "model_plan_hash": metadata["modelPlanHash"],
        "observation_status": node["observation_status"],
        "node_activity_count": sum(event["event"] == "node_activity" for event in events),
        "events": [event["event"] for event in events],
    }


def main():
    source_tree = tree(SOURCE)
    cache_tree = tree(CACHE)
    missing = sorted(set(source_tree) - set(cache_tree))
    extra = sorted(set(cache_tree) - set(source_tree))
    mismatches = sorted(key for key in set(source_tree) & set(cache_tree) if source_tree[key] != cache_tree[key])
    if missing or extra or mismatches:
        raise SystemExit("source/cache byte parity failed")

    first_completed, first_payload = run()
    resume_completed, resume_payload = run(first_payload["runId"])
    first = inspect(first_payload)
    resume = inspect(resume_payload)
    if first["cache"] != {"hits": 0, "misses": 1}:
        raise SystemExit("installed first-run cache contract failed")
    if resume["cache"] != {"hits": 1, "misses": 0} or resume["node_activity_count"] != 0:
        raise SystemExit("installed exact-resume contract failed")
    if first["runner_hash"] != sha256(RUNNER) or resume["runner_hash"] != sha256(RUNNER):
        raise SystemExit("installed runner hash binding failed")

    (REPORT / "parent-stdout-first.txt").write_text(first_completed.stdout)
    (REPORT / "parent-stderr-first.txt").write_text(first_completed.stderr)
    (REPORT / "parent-stdout-resume.txt").write_text(resume_completed.stdout)
    (REPORT / "parent-stderr-resume.txt").write_text(resume_completed.stderr)
    readback = subprocess.run(
        ["codex", "plugin", "list", "--marketplace", "graph-run", "--available", "--json"],
        env={**os.environ, "CODEX_HOME": str(Path.home() / ".codex")},
        capture_output=True,
        text=True,
        check=True,
    )
    (REPORT / "plugin-list-readback.json").write_text(readback.stdout)
    plugin = json.loads(readback.stdout)["installed"][0]
    if plugin["pluginId"] != "graph-run@graph-run" or plugin["version"] != "0.3.1" or not plugin["installed"] or not plugin["enabled"]:
        raise SystemExit("fresh plugin registry readback failed")

    receipt = {
        "schema_version": "codexchild.v031-canonical-install-r4.v1",
        "status": "PASS",
        "plugin_id": "graph-run@graph-run",
        "version": "0.3.1",
        "cache_path": str(CACHE),
        "source_path": str(SOURCE),
        "source_file_count": len(source_tree),
        "cache_file_count": len(cache_tree),
        "missing": missing,
        "extra": extra,
        "mismatches": mismatches,
        "byte_parity": True,
        "runner_sha256": sha256(RUNNER),
        "model_plan_sha256": sha256(PLAN),
        "first": first,
        "resume": resume,
        "fresh_process_registry": {
            "installed": plugin["installed"],
            "enabled": plugin["enabled"],
            "version": plugin["version"],
            "readback_sha256": sha256(REPORT / "plugin-list-readback.json"),
        },
        "sandbox": "read-only",
        "external_side_effect": False,
        "backup": "/Users/gimsuyeong/.codex/backups/graph-run-v031-postsync-20260825T121824+0900",
        "backup_posture": "POSTSYNC_NOT_PREINSTALL",
        "rollback_commit": "c3dc59750024b23919912839b03d15e322686df5",
        "raw_secret_recorded": False,
    }
    receipt_path = REPORT / "CANONICAL_INSTALL_R4_EVIDENCE.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "status": "PASS",
        "first_run_id": first["run_id"],
        "resume_run_id": resume["run_id"],
        "source_file_count": len(source_tree),
        "cache_file_count": len(cache_tree),
        "receipt": str(receipt_path),
        "receipt_sha256": sha256(receipt_path),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
