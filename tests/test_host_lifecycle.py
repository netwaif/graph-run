import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_codex_runner import RunnerFixture

ROOT = Path(__file__).resolve().parents[1]
HOST = ROOT / "plugins/graph-run/skills/graph-run/templates/host-lifecycle.js"
CHECK = ROOT / "plugins/graph-run/skills/graph-run/scripts/check_script.sh"

AXES = [
    {"name": "분기", "question": "count known?", "signal": "no", "leans": "graph"},
    {"name": "실패", "question": "fail paths differ?", "signal": "yes", "leans": "graph"},
    {"name": "격리", "question": "isolation helps?", "signal": "yes", "leans": "graph"},
    {"name": "재개", "question": "resume needed?", "signal": "yes", "leans": "graph"},
    {"name": "합류", "question": "must join?", "signal": "yes", "leans": "graph"},
]
FIT = {"verdict": "graph", "recommendation": "graph", "axes": AXES}
FIT_V = {"pass": True, "notes": "ok"}
DESIGN = {"nodes": [{"name": "extract", "input": "one source", "schema": "places", "model": "sonnet", "isolation": "no other sources", "count_source": "item count"}], "edges": [{"fail_class": "missing", "route": "retry lookup"}]}
DESIGN_V = {"pass": True, "notes": "ok"}


class TestHostLifecycle(unittest.TestCase):
    def test_host_template_dry_check_passes(self):
        self.assertTrue(HOST.is_file())
        completed = subprocess.run(["bash", str(CHECK), str(HOST)], capture_output=True, text=True)
        self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

    def test_host_stops_at_owner_after_inner_fit_and_design_loops(self):
        fx = RunnerFixture()
        outputs = [FIT, FIT_V, DESIGN, DESIGN_V]
        completed, payload = fx.run(
            HOST.read_text(),
            args={"task": "split this work", "owner_approved": False},
            extra_cli=["--require-lifecycle"],
            env={"FAKE_CODEX_OUTPUTS": json.dumps(outputs)},
        )
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        self.assertEqual(payload["result"]["waiting"], "OWNER_GATE")
        self.assertEqual(len(payload["result"]["fit"]["axes"]), 5)
        self.assertEqual(payload["result"]["design"]["nodes"][0]["name"], "extract")
        self.assertEqual(len(fx.calls()), 4)
        self.assertNotIn("execute", payload["result"])

    def test_host_ignores_owner_approved_and_still_waits(self):
        fx = RunnerFixture()
        receipt = "b" * 64
        state_path = fx.cwd / "lifecycle-state.json"
        state_path.write_text(json.dumps({
            "nodes": {"OWNER_GATE": {"status": "PASS", "receipt_sha256": receipt}},
        }))
        outputs = [FIT, FIT_V, DESIGN, DESIGN_V]
        completed, payload = fx.run(
            HOST.read_text(),
            args={"task": "split this work", "owner_approved": True},
            extra_cli=["--require-lifecycle", "--lifecycle-state", str(state_path)],
            env={"FAKE_CODEX_OUTPUTS": json.dumps(outputs)},
        )
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        self.assertEqual(payload["result"]["waiting"], "OWNER_GATE")
        self.assertEqual(len(fx.calls()), 4)

    def test_unfit_verdict_stops_before_any_design_call(self):
        for verdict in ("session", "loop", "subagent"):
            with self.subTest(verdict=verdict):
                fx = RunnerFixture()
                unfit = {"verdict": verdict, "recommendation": f"use {verdict}", "axes": AXES}
                completed, payload = fx.run(
                    HOST.read_text(),
                    args={"task": "trivial rename"},
                    extra_cli=["--require-lifecycle"],
                    env={"FAKE_CODEX_OUTPUTS": json.dumps([unfit, FIT_V])},
                )
                self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
                self.assertEqual(payload["result"]["stop"], "not-graph")
                self.assertEqual(payload["result"]["fit"]["verdict"], verdict)
                self.assertNotIn("design", payload["result"])
                self.assertEqual(len(fx.calls()), 2)

    def test_verdict_outside_the_four_branches_is_schema_fail_closed(self):
        fx = RunnerFixture()
        bogus = {"verdict": "graph-ish", "recommendation": "maybe", "axes": AXES}
        completed, payload = fx.run(
            HOST.read_text(),
            args={"task": "ambiguous"},
            extra_cli=["--require-lifecycle"],
            env={"FAKE_CODEX_OUTPUTS": json.dumps([bogus, FIT_V])},
        )
        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual(payload["error"]["code"], "STRUCTURED_OUTPUT_SCHEMA_MISMATCH")

    def test_fit_without_five_axes_stops_before_design(self):
        fx = RunnerFixture()
        short = {"verdict": "graph", "recommendation": "graph", "axes": AXES[:3]}
        completed, payload = fx.run(
            HOST.read_text(),
            args={"task": "split this work"},
            extra_cli=["--require-lifecycle"],
            env={"FAKE_CODEX_OUTPUTS": json.dumps([short, FIT_V])},
        )
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        self.assertEqual(payload["result"]["stop"], "fit-axes-missing")
        self.assertNotIn("design", payload["result"])
        self.assertEqual(len(fx.calls()), 2)

    def test_host_template_has_no_scaffold_or_execute_stub_agents(self):
        source = HOST.read_text()
        self.assertNotIn("SCAFFOLD", source)
        self.assertNotIn("EXECUTE", source)
        self.assertNotIn("owner_approved", source)
        spec = json.loads((ROOT / "plugins/graph-run/skills/graph-run/templates/host-routing-spec.json").read_text())
        self.assertEqual(
            sorted(spec["nodes"]),
            [
                "design", "design_retry1", "design_verifier", "design_verifier_retry1",
                "fit", "fit_retry1", "fit_verifier", "fit_verifier_retry1",
            ],
        )

    def test_retry_runs_under_model_plan_and_carries_verifier_notes(self):
        sys.path.insert(0, str(ROOT / "plugins/graph-run/skills/graph-run/scripts"))
        from vendor_tier import assign
        spec = json.loads((ROOT / "plugins/graph-run/skills/graph-run/templates/host-routing-spec.json").read_text())
        plan_nodes = {
            name: {"task": node["task"], "role": node["role"], **assign(node)}
            for name, node in spec["nodes"].items()
        }
        fx = RunnerFixture()
        reject = {"pass": False, "notes": "축 근거가 비어 있음 — 반려"}
        outputs = [FIT, reject, FIT, FIT_V, DESIGN, DESIGN_V]
        completed, payload = fx.run(
            HOST.read_text(),
            args={"task": "split this work"},
            extra_cli=["--require-lifecycle"],
            model_plan=fx.model_plan(plan_nodes),
            env={"FAKE_CODEX_OUTPUTS": json.dumps(outputs)},
        )
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        self.assertEqual(payload["result"]["waiting"], "OWNER_GATE")
        claude = fx.claude_calls()
        grok = fx.grok_calls()
        gemini = fx.gemini_calls()
        self.assertEqual(
            (len(claude), len(grok), len(gemini)),
            (3, 2, 1),  # fit·fit_retry1·design → opus / fit_verifier ×2 → grok / design_verifier → gemini
        )
        retry_argv = claude[1]["argv"]
        retry_prompt = retry_argv[retry_argv.index("-p") + 1]
        self.assertIn("축 근거가 비어 있음", retry_prompt)
        self.assertIn("split this work", retry_prompt)

    def test_model_plan_uses_cheapest_capable_work_tier(self):
        sys.path.insert(0, str(ROOT / "plugins/graph-run/skills/graph-run/scripts"))
        from vendor_tier import assign
        spec = json.loads((ROOT / "plugins/graph-run/skills/graph-run/templates/host-routing-spec.json").read_text())
        nodes = {
            name: {
                "task": node["task"],
                "role": node["role"],
                **assign(node),
            }
            for name, node in spec["nodes"].items()
        }
        self.assertEqual(nodes["fit"]["model"], "opus")
        self.assertEqual(nodes["fit_verifier"]["model"], "grok-4.6")
        fx = RunnerFixture()
        outputs = [FIT, FIT_V, DESIGN, DESIGN_V]
        completed, payload = fx.run(
            HOST.read_text(),
            args={"task": "split this work"},
            extra_cli=["--require-lifecycle"],
            model_plan=fx.model_plan({
                "fit": nodes["fit"],
                "fit_verifier": nodes["fit_verifier"],
                "design": nodes["design"],
                "design_verifier": nodes["design_verifier"],
            }),
            env={"FAKE_CODEX_OUTPUTS": json.dumps(outputs)},
        )
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        status = json.loads((Path(payload["runDir"]) / "live-status.json").read_text())
        by_name = {n["name"]: n for n in status["nodes"].values() if n.get("kind") == "agent"}
        self.assertEqual(by_name["fit"]["model_requested"], "opus")
        self.assertNotEqual(by_name["fit"]["model_requested"], by_name["fit_verifier"]["model_requested"])


if __name__ == "__main__":
    unittest.main()
