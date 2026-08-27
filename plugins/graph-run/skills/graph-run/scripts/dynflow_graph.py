#!/usr/bin/env python3
"""Map graph-run runner live-status into Dynflow's Graph JSON.

The widget HTML is a copy of Dynflow (MIT, Copyright 2026 Dynflow Contributors).
This converter is original: it reads codex_runner live-status/events, not Claude
wf_*.json files.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

PHASE_ORDER = ("FIT", "DESIGN", "OWNER_GATE", "SCAFFOLD", "EXECUTE")
STATE = {
    "pending": "queued",
    "queued": "queued",
    "running": "running",
    "done": "done",
    "PASS": "done",
    "success": "done",
    "FAIL": "error",
    "failed": "error",
    "WAITING_OWNER": "queued",
}


def _load(path: Path, default):
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def graph_from_run(run_dir: Path) -> dict:
    run_dir = Path(run_dir)
    live = _load(run_dir / "live-status.json", {})
    nodes_in = live.get("nodes") or {}
    nodes = []
    edges = []
    prev_phase = None
    for index, name in enumerate(PHASE_ORDER):
        pid = f"phase:{name}"
        raw = nodes_in.get(name) or {}
        status = raw.get("status")
        nodes.append({
            "id": pid,
            "label": name,
            "kind": "phase",
            "parent": None,
            "state": STATE.get(status, status) if isinstance(status, str) else None,
            "data": {"detail": name, "index": index + 1},
        })
        if prev_phase:
            edges.append({
                "id": f"e-phase-{prev_phase}-{name}",
                "source": f"phase:{prev_phase}",
                "target": pid,
                "kind": "phase",
            })
        prev_phase = name
    agents = []
    for key, raw in nodes_in.items():
        if raw.get("kind") != "agent":
            continue
        phase = raw.get("phase") or "FIT"
        if phase not in PHASE_ORDER:
            phase = PHASE_ORDER[0]
        agents.append({
            "id": key,
            "label": raw.get("name") or raw.get("task") or key,
            "kind": "agent",
            "parent": f"phase:{phase}",
            "state": STATE.get(raw.get("status"), raw.get("status") or "queued"),
            "data": {
                "model": raw.get("model_requested"),
                "effort": raw.get("effort_requested"),
                "role": raw.get("role"),
                "task": raw.get("task"),
                "phase": phase,
                "elapsed_ms": raw.get("elapsed_ms"),
                "opKind": "agent",
            },
        })
    nodes.extend(agents)
    result = None
    result_path = run_dir / "result.json"
    if result_path.is_file():
        result = result_path.read_text()[:2000]
    return {
        "nodes": nodes,
        "edges": edges,
        "meta": {
            "title": live.get("run_id") or run_dir.name,
            "kind": "run",
            "status": live.get("status"),
            "agent_count": len(agents),
            "script_path": str(run_dir),
            "result": result,
        },
    }


def run_summary(run_dir: Path) -> dict:
    live = _load(Path(run_dir) / "live-status.json", {})
    agents = [n for n in (live.get("nodes") or {}).values() if n.get("kind") == "agent"]
    return {
        "run_id": live.get("run_id") or Path(run_dir).name,
        "workflow_name": live.get("run_id") or Path(run_dir).name,
        "status": live.get("status") or "unknown",
        "timestamp": live.get("started_at") or live.get("updated_at"),
        "agent_count": len(agents),
        "total_tokens": 0,
        "duration_ms": 0,
        "project": "graph-run",
        "path": str(run_dir),
    }


def chat_view(run_dir: Path) -> str:
    g = graph_from_run(run_dir)
    lines = [
        "graph-run (Dynflow DAG clone — not Claude Code's closed widget)",
        "",
        "| 칸(phase) | 상태 | 안쪽 에이전트 | 모델 | 역할 |",
        "|---|---|---|---|---|",
    ]
    phases = [n for n in g["nodes"] if n["kind"] == "phase"]
    agents = [n for n in g["nodes"] if n["kind"] == "agent"]
    for phase in phases:
        inner = [a for a in agents if a.get("parent") == phase["id"]]
        if not inner:
            lines.append(f"| {phase['label']} | {phase.get('state') or '-'} | (empty) | - | - |")
            continue
        for agent in inner:
            lines.append(
                f"| {phase['label']} | {phase.get('state') or '-'} | {agent['label']} | "
                f"{agent['data'].get('model') or '-'} | {agent['data'].get('role') or '-'} |"
            )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--chat", action="store_true")
    args = parser.parse_args()
    run_dir = Path(args.run_dir)
    if args.chat:
        print(chat_view(run_dir), end="")
    else:
        print(json.dumps(graph_from_run(run_dir)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
