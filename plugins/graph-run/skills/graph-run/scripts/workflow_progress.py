#!/usr/bin/env python3
"""Public workflow-progress IA over graph-run journals.

Interaction grammar taken from published docs, not from decompiled UIs:
- Claude /workflows: run → phase (count, elapsed) → agent (recent events, result)
- Codex /agents: root run + child status
- Grok dashboard: Needs input / Working / Idle / Completed / Failed

Data is runner live-status + events.jsonl. Raw prompts stay off this surface.
"""
from __future__ import annotations

import json
from pathlib import Path

PHASE_ORDER = ("FIT", "DESIGN", "OWNER_GATE", "SCAFFOLD", "EXECUTE")
BUCKET = {
    "WAITING_OWNER": "Needs input",
    "waiting": "Needs input",
    "running": "Working",
    "queued": "Idle",
    "pending": "Idle",
    "success": "Completed",
    "done": "Completed",
    "PASS": "Completed",
    "failed": "Failed",
    "FAIL": "Failed",
    "error": "Failed",
}


def _load(path: Path, default):
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def _bucket(status: str | None) -> str:
    if not status:
        return "Idle"
    return BUCKET.get(status, "Idle")


def _events_by_node(run_dir: Path) -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = {}
    events_path = run_dir / "events.jsonl"
    if not events_path.is_file():
        return grouped
    for line in events_path.read_text().splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        node_id = event.get("node_id")
        if not node_id:
            continue
        grouped.setdefault(str(node_id), []).append({
            "event": event.get("event"),
            "status": event.get("status"),
            "detail": event.get("detail"),
            "phase": event.get("phase"),
        })
    return grouped


def _result_preview(run_dir: Path, node_id: str) -> str:
    path = run_dir / "transcripts" / node_id / "last-message.txt"
    if not path.is_file():
        return ""
    return path.read_text()[:800]


def _phase_names(nodes_in: dict) -> list[str]:
    """lifecycle 순서 먼저, 그다음 도메인 런의 페이즈(예: 'Make')를 등장 순서대로."""
    names = [name for name in PHASE_ORDER if name in nodes_in]
    for node in nodes_in.values():
        if node.get("kind") != "agent":
            continue
        phase = node.get("phase") or "FIT"
        if phase not in names:
            names.append(phase)
    return names or list(PHASE_ORDER)


def progress_from_run(run_dir: Path) -> dict:
    run_dir = Path(run_dir)
    live = _load(run_dir / "live-status.json", {})
    nodes_in = live.get("nodes") or {}
    events = _events_by_node(run_dir)
    phases = []
    for name in _phase_names(nodes_in):
        raw = nodes_in.get(name) or {}
        agents = []
        elapsed = 0
        for key, node in nodes_in.items():
            if node.get("kind") != "agent":
                continue
            phase = node.get("phase") or "FIT"
            if phase != name:
                continue
            elapsed_ms = int(node.get("elapsed_ms") or 0)
            elapsed += elapsed_ms
            agents.append({
                "id": key,
                "name": node.get("name") or node.get("task") or key,
                "task": node.get("task"),
                "role": node.get("role"),
                "model": node.get("model_requested"),
                "effort": node.get("effort_requested"),
                "status": node.get("status"),
                "elapsed_ms": elapsed_ms,
                "recent": events.get(key, [])[-12:],
                "result_preview": _result_preview(run_dir, key),
            })
        phases.append({
            "name": name,
            "status": raw.get("status") or "pending",
            "agent_count": len(agents),
            "elapsed_ms": elapsed,
            "agents": agents,
        })
    return {
        "run_id": live.get("run_id") or run_dir.name,
        "status": live.get("status"),
        "bucket": _bucket(live.get("status")),
        "started_at": live.get("started_at"),
        "phases": phases,
        "ia": {
            "select": "phase then agent",
            "drill": "Enter/click",
            "back": "Esc",
            "source": "public Claude /workflows + Codex /agents + Grok dashboard",
        },
    }
