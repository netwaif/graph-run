#!/usr/bin/env python3
import json
import tempfile
import unittest
from pathlib import Path
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / "plugins/graph-run/skills/graph-run/scripts/dynflow_graph.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("dynflow_graph", MOD)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestDynflowGraph(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="dynflow-graph-"))
        self.run_dir = self.root / "runs" / "gr_test"
        self.run_dir.mkdir(parents=True)
        (self.run_dir / "transcripts" / "node-0001").mkdir(parents=True)
        (self.run_dir / "transcripts" / "node-0001" / "last-message.txt").write_text('{"verdict":"graph"}\n')
        (self.run_dir / "live-status.json").write_text(json.dumps({
            "schema_version": "codexchild.live-status.v1",
            "run_id": "gr_test",
            "status": "running",
            "started_at": "2026-08-26T06:36:11.647Z",
            "nodes": {
                "FIT": {"kind": "lifecycle", "status": "PASS", "node_id": "FIT"},
                "DESIGN": {"kind": "lifecycle", "status": "running", "node_id": "DESIGN"},
                "OWNER_GATE": {"kind": "lifecycle", "status": "pending", "node_id": "OWNER_GATE"},
                "SCAFFOLD": {"kind": "lifecycle", "status": "pending", "node_id": "SCAFFOLD"},
                "node-0001": {
                    "kind": "agent", "status": "done", "name": "fit",
                    "task": "Fit check", "role": "ARCHITECT", "phase": "FIT",
                    "model_requested": "grok-4.6", "effort_requested": "high",
                    "elapsed_ms": 312000,
                },
                "node-0002": {
                    "kind": "agent", "status": "running", "name": "design",
                    "task": "Graph design", "role": "ARCHITECT", "phase": "DESIGN",
                    "model_requested": "grok-4.6", "effort_requested": "high",
                    "elapsed_ms": 1,
                },
            },
        }))
        (self.run_dir / "events.jsonl").write_text("\n".join([
            json.dumps({"event": "lifecycle_seed", "node_ids": ["FIT", "DESIGN", "OWNER_GATE", "SCAFFOLD"]}),
            json.dumps({"event": "node_start", "node_id": "node-0001", "phase": "FIT", "name": "fit"}),
            json.dumps({"event": "node_end", "node_id": "node-0001", "phase": "FIT", "status": "success"}),
            json.dumps({"event": "node_start", "node_id": "node-0002", "phase": "DESIGN", "name": "design"}),
        ]) + "\n")

    def test_agents_sit_inside_phase_boxes_with_model(self):
        g = load_mod().graph_from_run(self.run_dir)
        phases = [n for n in g["nodes"] if n["kind"] == "phase"]
        self.assertEqual([n["label"] for n in phases], ["FIT", "DESIGN", "OWNER_GATE", "SCAFFOLD", "EXECUTE"])
        agents = [n for n in g["nodes"] if n["kind"] == "agent"]
        self.assertEqual(len(agents), 2)
        fit = next(n for n in agents if n["id"] == "node-0001")
        self.assertEqual(fit["parent"], "phase:FIT")
        self.assertEqual(fit["data"]["model"], "grok-4.6")
        self.assertEqual(fit["data"]["role"], "ARCHITECT")
        self.assertEqual(fit["state"], "done")
        design = next(n for n in agents if n["id"] == "node-0002")
        self.assertEqual(design["parent"], "phase:DESIGN")
        self.assertEqual(design["state"], "running")
        self.assertTrue(any(e["source"] == "phase:FIT" and e["target"] == "phase:DESIGN" for e in g["edges"]))

    def test_chat_table_lists_phase_model_and_inner_agents(self):
        text = load_mod().chat_view(self.run_dir)
        self.assertIn("| FIT |", text)
        self.assertIn("grok-4.6", text)
        self.assertIn("fit", text)
        self.assertIn("ARCHITECT", text)


if __name__ == "__main__":
    unittest.main()
