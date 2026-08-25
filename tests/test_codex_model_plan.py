import hashlib
import json
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
COMPILER = ROOT / "plugins/graph-run/skills/graph-run/scripts/codex_model_plan.py"


class TestCodexModelPlan(unittest.TestCase):
    def test_rejects_incomplete_axes_before_calling_router(self):
        root = Path(tempfile.mkdtemp(prefix="graph-run-model-plan-invalid-test-"))
        router = root / "router.py"
        marker = root / "router-called"
        router.write_text(textwrap.dedent(f"""\
            #!/usr/bin/env python3
            from pathlib import Path
            Path({str(marker)!r}).write_text('called')
            print('{{"route":"DIRECT","model":"gpt-5.6-luna","effort":"low","model_effort_selectable":true}}')
        """))
        router.chmod(0o755)
        spec = root / "routing-spec.json"
        spec.write_text(json.dumps({
            "schema_version": "codexchild.routing-spec.v1",
            "surface": "codex",
            "nodes": {
                "incomplete": {
                    "task": "Incomplete routing declaration",
                    "router_task": "Mechanical task",
                    "role": "mechanical",
                    "axes": {
                        "verifiable": "yes",
                        "failcost": "low",
                        "volume": "high",
                    },
                    "axes_ext": {
                        "handoff_cost": "low",
                        "spec_readiness": "executable",
                        "decomposability": "independent",
                        "verifier_available": "yes",
                    },
                    "optimization_goal": "cost",
                }
            },
        }))
        output = root / "model-plan.json"
        completed = subprocess.run(
            [
                "python3",
                str(COMPILER),
                "--router",
                str(router),
                "--spec",
                str(spec),
                "--output",
                str(output),
            ],
            capture_output=True,
            text=True,
        )

        self.assertEqual(completed.returncode, 2)
        self.assertIn("missing required axes", completed.stderr)
        self.assertFalse(marker.exists(), "invalid spec must fail before router execution")
        self.assertFalse(output.exists())

    def test_compiles_router_recommendations_into_immutable_plan(self):
        root = Path(tempfile.mkdtemp(prefix="graph-run-model-plan-test-"))
        router = root / "router.py"
        calls = root / "router-calls.jsonl"
        router.write_text(textwrap.dedent("""\
            #!/usr/bin/env python3
            import json
            import os
            import sys

            args = sys.argv[1:]
            with open(os.environ["FAKE_ROUTER_CALLS"], "a", encoding="utf-8") as handle:
                handle.write(json.dumps(args) + "\\n")
            task = args[1]
            mechanical = "mechanical" in task.lower()
            print(json.dumps({
                "route": "DIRECT",
                "surface": "codex-cli",
                "model": "gpt-5.6-luna" if mechanical else "gpt-5.6-terra",
                "effort": "low" if mechanical else "medium",
                "model_effort_selectable": True,
                "router_version": "2.0.0",
                "decision_source": "heuristic",
                "evidence_tier": "anecdotal",
            }))
        """))
        router.chmod(0o755)
        spec = root / "routing-spec.json"
        spec.write_text(json.dumps({
            "schema_version": "codexchild.routing-spec.v1",
            "surface": "codex",
            "nodes": {
                "extract": {
                    "task": "Extract stable identifiers",
                    "router_task": "Mechanical extraction with an exact verifier",
                    "role": "mechanical",
                    "axes": {
                        "verifiable": "yes",
                        "failcost": "low",
                        "volume": "high",
                        "depth": "shallow",
                    },
                    "axes_ext": {
                        "handoff_cost": "low",
                        "spec_readiness": "executable",
                        "decomposability": "independent",
                        "context_dependency": "low",
                        "verifier_available": "yes",
                    },
                    "optimization_goal": "cost",
                },
                "implement": {
                    "task": "Implement bounded feature",
                    "router_task": "Implementation from an executable specification",
                    "role": "implementation-producer",
                    "axes": {
                        "verifiable": "yes",
                        "failcost": "mid",
                        "volume": "low",
                        "depth": "mid",
                    },
                    "axes_ext": {
                        "handoff_cost": "high",
                        "spec_readiness": "executable",
                        "decomposability": "single",
                        "context_dependency": "high",
                        "verifier_available": "yes",
                    },
                    "optimization_goal": "quality",
                },
            },
        }, ensure_ascii=False))
        output = root / "model-plan.json"
        completed = subprocess.run(
            [
                "python3",
                str(COMPILER),
                "--router",
                str(router),
                "--spec",
                str(spec),
                "--output",
                str(output),
            ],
            capture_output=True,
            text=True,
            env={**__import__("os").environ, "FAKE_ROUTER_CALLS": str(calls)},
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertTrue(output.is_file())
        plan = json.loads(output.read_text())
        self.assertEqual(plan["schema_version"], "codexchild.model-plan.v1")
        self.assertEqual(plan["compiler"]["name"], "graph-run-codex-model-plan")
        self.assertEqual(plan["compiler"]["version"], "0.3.1")
        self.assertEqual(
            plan["compiler"]["sha256"],
            hashlib.sha256(COMPILER.read_bytes()).hexdigest(),
        )
        self.assertEqual(plan["router"]["name"], "cross-vendor-model-effort-router")
        self.assertEqual(plan["router"]["version"], "2.0.0")
        self.assertEqual(plan["router"]["sha256"], hashlib.sha256(router.read_bytes()).hexdigest())
        self.assertEqual(plan["source_spec"]["sha256"], hashlib.sha256(spec.read_bytes()).hexdigest())
        self.assertEqual(plan["nodes"]["extract"]["model"], "gpt-5.6-luna")
        self.assertEqual(plan["nodes"]["extract"]["effort"], "low")
        self.assertEqual(plan["nodes"]["implement"]["model"], "gpt-5.6-terra")
        self.assertEqual(plan["nodes"]["implement"]["effort"], "medium")
        self.assertEqual(plan["nodes"]["implement"]["task"], "Implement bounded feature")
        self.assertEqual(plan["nodes"]["implement"]["role"], "implementation-producer")
        self.assertNotIn("router_task", plan["nodes"]["implement"])
        self.assertEqual(plan["nodes"]["implement"]["observation_status"], "requested_not_verified")
        recommendation = plan["nodes"]["implement"]["recommendation"]
        self.assertEqual(recommendation["task"], plan["nodes"]["implement"]["task"])
        self.assertEqual(recommendation["role"], plan["nodes"]["implement"]["role"])
        self.assertEqual(recommendation["model"], plan["nodes"]["implement"]["model"])
        self.assertEqual(recommendation["effort"], plan["nodes"]["implement"]["effort"])
        self.assertEqual(
            plan["nodes"]["implement"]["recommendation_sha256"],
            hashlib.sha256(json.dumps(
                recommendation,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")).hexdigest(),
        )

        router_calls = [json.loads(line) for line in calls.read_text().splitlines()]
        self.assertEqual(len(router_calls), 2)
        for argv in router_calls:
            self.assertEqual(argv[0], "recommend")
            self.assertEqual(argv[argv.index("--surface") + 1], "codex")
            self.assertIn("--axes", argv)
            self.assertIn("--axes-ext", argv)
            self.assertIn("--optimization-goal", argv)

        receipt = json.loads(completed.stdout)
        self.assertTrue(receipt["ok"])
        self.assertRegex(receipt["model_plan_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(receipt["nodes"], 2)


if __name__ == "__main__":
    unittest.main()
