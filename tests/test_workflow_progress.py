#!/usr/bin/env python3
import json
import tempfile
import unittest
from pathlib import Path
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "plugins/graph-run/skills/graph-run/scripts/workflow_progress.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("workflow_progress", MOD)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestWorkflowProgress(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="workflow-progress-"))
        self.run_dir = self.root / "runs" / "gr_test"
        self.run_dir.mkdir(parents=True)
        node_dir = self.run_dir / "transcripts" / "node-0001"
        node_dir.mkdir(parents=True)
        (node_dir / "last-message.txt").write_text('{"verdict":"graph"}\n')
        (node_dir / "prompt.txt").write_text("SECRET_PROMPT_DO_NOT_PUBLISH\n")
        (self.run_dir / "live-status.json").write_text(json.dumps({
            "schema_version": "codexchild.live-status.v1",
            "run_id": "gr_test",
            "status": "WAITING_OWNER",
            "started_at": "2026-08-26T06:36:11.647Z",
            "nodes": {
                "FIT": {"kind": "lifecycle", "status": "PASS", "node_id": "FIT"},
                "DESIGN": {"kind": "lifecycle", "status": "PASS", "node_id": "DESIGN"},
                "OWNER_GATE": {"kind": "lifecycle", "status": "WAITING_OWNER", "node_id": "OWNER_GATE"},
                "SCAFFOLD": {"kind": "lifecycle", "status": "pending", "node_id": "SCAFFOLD"},
                "node-0001": {
                    "kind": "agent", "status": "done", "name": "fit",
                    "task": "Fit check", "role": "ARCHITECT", "phase": "FIT",
                    "model_requested": "opus", "effort_requested": "ultra",
                    "elapsed_ms": 312000,
                },
                "node-0002": {
                    "kind": "agent", "status": "done", "name": "fit_verifier",
                    "task": "Fit verify", "role": "EVALUATOR", "phase": "FIT",
                    "model_requested": "grok-4.6", "effort_requested": "high",
                    "elapsed_ms": 4000,
                },
            },
        }))
        (self.run_dir / "events.jsonl").write_text("\n".join([
            json.dumps({"event": "node_queued", "node_id": "node-0001", "phase": "FIT", "task": "Fit check"}),
            json.dumps({"event": "node_start", "node_id": "node-0001", "phase": "FIT", "name": "fit"}),
            json.dumps({"event": "node_activity", "node_id": "node-0001", "detail": "tool:read"}),
            json.dumps({"event": "node_end", "node_id": "node-0001", "phase": "FIT", "status": "success"}),
        ]) + "\n")

    def test_phases_then_agents_then_recent_events(self):
        view = load_mod().progress_from_run(self.run_dir)
        self.assertEqual(view["run_id"], "gr_test")
        self.assertEqual(view["bucket"], "Needs input")
        names = [p["name"] for p in view["phases"]]
        # 페이즈는 live-status에 실재하는 것만, lifecycle 순서 우선 (빈 EXECUTE 패딩 없음)
        self.assertEqual(names, ["FIT", "DESIGN", "OWNER_GATE", "SCAFFOLD"])
        fit = view["phases"][0]
        self.assertEqual(fit["agent_count"], 2)
        self.assertEqual(fit["elapsed_ms"], 316000)
        agents = {a["name"]: a for a in fit["agents"]}
        self.assertEqual(agents["fit"]["model"], "opus")
        self.assertEqual(agents["fit_verifier"]["role"], "EVALUATOR")
        recent = [e["event"] for e in agents["fit"]["recent"]]
        self.assertEqual(recent, ["node_queued", "node_start", "node_activity", "node_end"])
        self.assertIn("graph", agents["fit"]["result_preview"])
        self.assertNotIn("SECRET_PROMPT_DO_NOT_PUBLISH", json.dumps(view))

    def test_working_bucket_when_run_is_running(self):
        live = json.loads((self.run_dir / "live-status.json").read_text())
        live["status"] = "running"
        (self.run_dir / "live-status.json").write_text(json.dumps(live))
        view = load_mod().progress_from_run(self.run_dir)
        self.assertEqual(view["bucket"], "Working")


if __name__ == "__main__":
    unittest.main()
