#!/usr/bin/env python3
import json
import tempfile
import unittest
from pathlib import Path
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
REDUCER = ROOT / "plugins/graph-run/skills/graph-run/scripts/lifecycle_reduce.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("lifecycle_reduce", REDUCER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestLifecycleReduce(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="graph-run-lifecycle-"))
        self.runs = self.root / "state" / "runs"
        self.runs.mkdir(parents=True)
        (self.root / "graph-manifest.json").write_text(json.dumps({
            "mission_id": "M1",
            "graph_id": "G1",
            "nodes": [
                {"id": "FIT", "state": "PASS"},
                {"id": "DESIGN", "state": "PASS"},
                {"id": "OWNER_GATE", "state": "PASS"},
                {"id": "SCAFFOLD_DRY", "state": "PASS"},
                {"id": "E2_P3", "state": "RUNNING"},
                {"id": "E2_VR", "state": "PENDING"},
            ],
            "gates": {"G4_A8_DEPLOY": "CLOSED_NO_EFFECT"},
        }))

    def write_run(self, name, live, result):
        d = self.runs / name
        d.mkdir()
        (d / "live-status.json").write_text(json.dumps(live))
        (d / "result.json").write_text(json.dumps(result))
        return d

    def test_reducer_exists_and_does_not_hardcode_b_p0(self):
        self.assertTrue(REDUCER.is_file())
        text = REDUCER.read_text()
        self.assertNotIn("B_P0", text)
        self.assertNotIn("E2_P0", text)

    def test_uses_latest_domain_node_not_first_barrier(self):
        self.write_run("gr_old", {"status": "success", "nodes": {}}, {
            "ok": True,
            "result": {"B_P0": {"pass": True, "fail_class": "NONE"}},
        })
        self.write_run("gr_new", {
            "status": "success",
            "nodes": {
                "node-0001": {
                    "name": "e2_regression_evaluator",
                    "role": "EVALUATOR",
                    "status": "done",
                    "model_requested": "grok-4.6",
                    "effort_requested": "high",
                    "elapsed_ms": 1200,
                    "phase": "B_P3",
                }
            },
        }, {
            "ok": True,
            "result": {
                "B_P3": {
                    "pass": False,
                    "fail_class": "INPUT_DRIFT",
                    "next_safe_resume": "gr:x:E2_P2",
                }
            },
        })
        out = load_mod().reduce(self.root)
        self.assertEqual(out["current_execution"]["domain_node"], "B_P3")
        self.assertIs(out["current_execution"]["domain_pass"], False)
        self.assertEqual(out["overall_state"], "FAIL")
        self.assertEqual([n["id"] for n in out["nodes"][:4]], ["FIT", "DESIGN", "OWNER_GATE", "SCAFFOLD_DRY"])
        p3 = next(n for n in out["nodes"] if n["id"] == "E2_P3")
        self.assertEqual(p3["state"], "FAIL")


if __name__ == "__main__":
    unittest.main()
