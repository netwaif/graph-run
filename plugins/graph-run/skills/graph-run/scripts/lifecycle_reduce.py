#!/usr/bin/env python3
"""Generic graph-run lifecycle reducer.

Shows the same 0-5 sequence Claude graph-run uses:
FIT → DESIGN → OWNER_GATE → SCAFFOLD → execution nodes.

Does not hardcode a domain barrier name. The latest run's result/live
phase selects the active domain node. Codex and Grok children are equal.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


PRELUDE = ("FIT", "DESIGN", "OWNER_GATE", "SCAFFOLD", "SCAFFOLD_DRY")


def load(path: Path, default):
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def latest_run(runs_dir: Path) -> Path | None:
    rows = [p for p in runs_dir.iterdir() if p.is_dir()] if runs_dir.is_dir() else []
    return max(rows, key=lambda p: p.stat().st_mtime) if rows else None


def domain_from(live: dict, result: dict):
    payload = result.get("result") or result.get("returned") or {}
    if not isinstance(payload, dict):
        return None, None, None, None
    phases = [node.get("phase") for node in (live.get("nodes") or {}).values() if node.get("phase")]
    for phase in reversed(phases):
        node = payload.get(phase)
        if isinstance(node, dict) and "pass" in node:
            return phase, node.get("pass"), node.get("fail_class"), node.get("next_safe_resume")
    keys = [key for key, value in payload.items() if isinstance(value, dict) and "pass" in value]
    if not keys:
        return None, None, None, None
    key = keys[-1]
    node = payload[key]
    return key, node.get("pass"), node.get("fail_class"), node.get("next_safe_resume")


def aliases(domain_node: str | None) -> list[str]:
    if not domain_node:
        return []
    names = [domain_node]
    if domain_node.startswith("B_"):
        rest = domain_node[2:]
        names.extend((rest, f"E2_{rest}"))
    return names


def apply_domain(nodes: list[dict], domain_node, domain_pass, fail_class, resume) -> None:
    names = set(aliases(domain_node))
    target = next((node for node in nodes if node.get("id") in names), None)
    if target is None:
        return
    if domain_pass is True:
        target["state"] = "PASS"
    elif domain_pass is False:
        target["state"] = "FAIL"
        if fail_class:
            target["fail_class"] = fail_class
    if resume:
        target["next_safe_resume"] = resume


def reduce(task_dir: Path) -> dict:
    task_dir = Path(task_dir)
    manifest = load(task_dir / "graph-manifest.json", {})
    runs_dir = task_dir / "state" / "runs"
    run = latest_run(runs_dir)
    live = load(run / "live-status.json", {}) if run else {}
    result = load(run / "result.json", {}) if run else {}
    domain_node, domain_pass, fail_class, resume = domain_from(live, result)
    nodes = [dict(node) for node in (manifest.get("nodes") or [])]
    if not nodes:
        nodes = [{"id": name, "state": "PENDING"} for name in PRELUDE]
    apply_domain(nodes, domain_node, domain_pass, fail_class, resume)
    if live.get("status") == "running":
        overall = "RUNNING"
    elif domain_pass is False:
        overall = "FAIL"
    elif domain_pass is True and not any(node.get("state") == "FAIL" for node in nodes):
        overall = "PASS"
    else:
        overall = next((node.get("state") for node in nodes if node.get("state") not in {"PASS", "PENDING"}), "UNKNOWN")
    current = None
    if run is not None:
        current = {
            "run_id": run.name,
            "runner_status": live.get("status", "unknown"),
            "domain_node": domain_node,
            "domain_pass": domain_pass,
            "fail_class": fail_class,
            "next_safe_resume": resume,
            "nodes": [
                {
                    "id": key,
                    "name": value.get("name"),
                    "role": value.get("role"),
                    "status": value.get("status"),
                    "model_requested": value.get("model_requested"),
                    "effort_requested": value.get("effort_requested"),
                    "observation_status": value.get("observation_status"),
                    "elapsed_ms": value.get("elapsed_ms"),
                    "phase": value.get("phase"),
                }
                for key, value in sorted((live.get("nodes") or {}).items())
            ],
        }
    return {
        "schema_version": "graph-run.lifecycle-status.v1",
        "mission_id": manifest.get("mission_id"),
        "graph_id": manifest.get("graph_id"),
        "design_id": manifest.get("design_id"),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "overall_state": overall,
        "g4_a8_effect": (manifest.get("gates") or {}).get("G4_A8_DEPLOY"),
        "nodes": nodes,
        "current_execution": current,
        "visibility_contract": {
            "private_chain_of_thought_exposed": False,
            "raw_prompt_exposed": False,
            "shown": ["purpose", "status", "fail_class", "effect/gate", "elapsed", "next_safe_resume"],
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--task-dir", required=True)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    task_dir = Path(args.task_dir)
    current = reduce(task_dir)
    if args.write:
        out = task_dir / "state" / "lifecycle-status.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_name("." + out.name + ".tmp")
        tmp.write_text(json.dumps(current, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
        tmp.replace(out)
    print(json.dumps({
        "status": "PASS",
        "overall_state": current["overall_state"],
        "domain_node": (current["current_execution"] or {}).get("domain_node"),
        "run_id": (current["current_execution"] or {}).get("run_id"),
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
