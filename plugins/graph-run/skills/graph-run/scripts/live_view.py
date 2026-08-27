#!/usr/bin/env python3
"""Host-neutral Live View for graph-run.

Claude shows FIT → DESIGN → OWNER_GATE → SCAFFOLD → execution as one
lifecycle. This viewer prints that same sequence from runner live-status
when present, else graph-manifest. It is a text Live View, not Claude's
native Workflow DAG widget.
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lifecycle_reduce import load, latest_run, reduce


def live_elapsed(live: dict, node: dict) -> str:
    elapsed = node.get("elapsed_ms")
    if live.get("status") == "running" and live.get("started_at") and node.get("status") == "running":
        try:
            started = datetime.fromisoformat(str(live["started_at"]).replace("Z", "+00:00"))
            elapsed = max(0, int((datetime.now(timezone.utc) - started).total_seconds() * 1000))
        except Exception:
            pass
    return f"{elapsed/1000:.1f}s" if isinstance(elapsed, (int, float)) else "-"


def render(task_dir: Path) -> None:
    status = reduce(task_dir)
    print("\033[2J\033[H", end="")
    print("GRAPH-RUN LIVE — FIT→DESIGN→OWNER→SCAFFOLD→execution, no fake %")
    print("time:", datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"))
    nodes = status.get("nodes") or []
    current = status.get("current_execution")
    run = latest_run(task_dir / "state" / "runs")
    live = load(run / "live-status.json", {}) if run else {}
    lifecycle = [
        (key, value)
        for key, value in (live.get("nodes") or {}).items()
        if isinstance(value, dict) and value.get("kind") == "lifecycle"
    ]
    print("\nLIFECYCLE")
    if lifecycle:
        print(" → ".join(f"{key}:{value.get('status')}" for key, value in lifecycle))
    elif nodes:
        print(" → ".join(f"{node.get('id')}:{node.get('state')}" for node in nodes))
        print("Overall:", status.get("overall_state"), "| G4/A8:", status.get("g4_a8_effect", "-"))
        active = next((node for node in nodes if node.get("state") in {"RUNNING", "FAIL", "BLOCKED", "WAITING_OWNER"}), None)
        if active:
            print(
                "Focus:", active.get("id"),
                "| gate:", active.get("gate", "-"),
                "| effect:", active.get("effect_class", "-"),
                "| next:", active.get("next_safe_resume", active.get("resume_key", "-")),
            )
    else:
        print("(none)")
    if current is None or run is None:
        print("\nNo native run yet.")
        return
    print("run:", current.get("run_id"))
    print("runner status:", current.get("runner_status"))
    print("domain:", current.get("domain_node") or "-", end=" ")
    if current.get("domain_pass") is True:
        print("PASS")
    elif current.get("domain_pass") is False:
        print("FAIL", current.get("fail_class") or "-")
    else:
        print("-")
    print("\nNODE ID    KIND        STATUS      ROLE               REQUESTED MODEL/EFFORT       ELAPSED   NAME")
    print("-" * 130)
    for node in current.get("nodes") or []:
        requested = f"{node.get('model_requested', '-')}/{node.get('effort_requested', '-')}"
        live_node = (live.get("nodes") or {}).get(node.get("id"), node)
        print(
            f"{node.get('id','-'):<10} {live_node.get('kind','agent'):<11} {node.get('status','-'):<11} "
            f"{node.get('role','-'):<18} {requested:<28} "
            f"{live_elapsed(live, node):<9} {node.get('name','-')}"
        )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--task-dir", required=True)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    task_dir = Path(args.task_dir)
    while True:
        render(task_dir)
        print("\nRefresh: 1s | Ctrl-C closes only this viewer.")
        if args.once:
            return 0
        time.sleep(1)


if __name__ == "__main__":
    raise SystemExit(main())
