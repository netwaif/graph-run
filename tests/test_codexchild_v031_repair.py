import hashlib
import json
import os
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "plugins/graph-run/skills/graph-run/scripts/codex_runner.mjs"
COMPILER = ROOT / "plugins/graph-run/skills/graph-run/scripts/codex_model_plan.py"
COMPILER_NAME = "graph-run-codex-model-plan"
ROUTER_NAME = "cross-vendor-model-effort-router"


def canonical_sha(value):
    payload = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


class RepairFixture:
    def __init__(self):
        self.root = Path(tempfile.mkdtemp(prefix="graph-run-v031-repair-test-"))
        self.cwd = self.root / "work tree"
        self.cwd.mkdir()
        self.state_dir = self.cwd / "state"
        self.codex_home = self.root / "codex home"
        self.codex_home.mkdir()
        self.calls_file = self.root / "codex-calls.jsonl"
        self.router = self.root / "router.py"
        self.router.write_text("# deterministic router fixture\n")
        self.spec = self.root / "routing-spec.json"
        self.spec.write_text('{"fixture":true}\n')
        fake_dir = self.root / "fake bin"
        fake_dir.mkdir()
        self.codex_bin = fake_dir / "codex"
        self.codex_bin.write_text(textwrap.dedent("""\
            #!/usr/bin/env node
            const fs = require('node:fs')
            const argv = process.argv.slice(2)
            fs.appendFileSync(process.env.FAKE_CODEX_CALLS, JSON.stringify({ argv }) + '\\n')
            const prompt = argv.at(-1)
            const delays = JSON.parse(process.env.FAKE_CODEX_DELAYS || '{}')
            const finish = () => {
              if (process.env.FAKE_CODEX_FAIL_PROMPT === prompt) process.exit(7)
              const lastIndex = argv.indexOf('--output-last-message')
              fs.writeFileSync(argv[lastIndex + 1], process.env.FAKE_CODEX_TEXT || 'fixture response')
            }
            const delay = Number(delays[prompt] || 0)
            if (delay > 0) setTimeout(finish, delay)
            else finish()
        """))
        self.codex_bin.chmod(0o755)

    def calls(self):
        if not self.calls_file.exists():
            return []
        return [json.loads(line) for line in self.calls_file.read_text().splitlines()]

    def recommendation(self, *, task, role, model, effort):
        return {
            "decision_source": "heuristic",
            "effort": effort,
            "evidence_tier": "anecdotal",
            "model": model,
            "model_effort_selectable": True,
            "role": role,
            "route": "DIRECT",
            "router_version": "2.0.0",
            "task": task,
        }

    def plan(self, nodes=None):
        nodes = nodes or {
            "worker": {
                "task": "Bounded worker task",
                "role": "implementation-producer",
                "model": "gpt-5.6-terra",
                "effort": "medium",
            }
        }
        compiled_nodes = {}
        for name, fields in nodes.items():
            recommendation = self.recommendation(**fields)
            compiled_nodes[name] = {
                **fields,
                "model_requested": fields["model"],
                "effort_requested": fields["effort"],
                "model_observed": None,
                "effort_observed": None,
                "observation_status": "requested_not_verified",
                "recommendation": recommendation,
                "recommendation_sha256": canonical_sha(recommendation),
            }
        return {
            "schema_version": "codexchild.model-plan.v1",
            "compiler": {
                "name": COMPILER_NAME,
                "version": "0.3.1",
                "source": str(COMPILER.resolve()),
                "sha256": hashlib.sha256(COMPILER.read_bytes()).hexdigest(),
            },
            "router": {
                "name": ROUTER_NAME,
                "version": "2.0.0",
                "source": str(self.router.resolve()),
                "sha256": hashlib.sha256(self.router.read_bytes()).hexdigest(),
            },
            "source_spec": {
                "source": str(self.spec.resolve()),
                "sha256": hashlib.sha256(self.spec.read_bytes()).hexdigest(),
            },
            "nodes": compiled_nodes,
        }

    def compiled_plan(self):
        self.router.write_text(textwrap.dedent("""\
            #!/usr/bin/env python3
            import json
            print(json.dumps({
                "route": "DIRECT",
                "model": "gpt-5.6-terra",
                "effort": "medium",
                "model_effort_selectable": True,
                "router_version": "2.0.0",
                "decision_source": "heuristic",
                "evidence_tier": "anecdotal",
            }))
        """))
        self.router.chmod(0o755)
        self.spec.write_text(json.dumps({
            "schema_version": "codexchild.routing-spec.v1",
            "surface": "codex",
            "nodes": {
                "worker": {
                    "task": "Bounded worker task",
                    "router_task": "Route a bounded worker task",
                    "role": "implementation-producer",
                    "axes": {
                        "verifiable": "yes", "failcost": "mid",
                        "volume": "low", "depth": "mid",
                    },
                    "axes_ext": {
                        "handoff_cost": "high", "spec_readiness": "executable",
                        "decomposability": "single", "context_dependency": "high",
                        "verifier_available": "yes",
                    },
                }
            },
        }))
        output = self.root / "compiled-plan-fixture.json"
        completed = subprocess.run([
            "python3", str(COMPILER), "--router", str(self.router),
            "--spec", str(self.spec), "--output", str(output),
        ], capture_output=True, text=True)
        if completed.returncode != 0:
            raise AssertionError(completed.stderr)
        return json.loads(output.read_text())

    def run(self, source, *, args=None, model_plan=None, env=None, resume_from=None):
        script = self.cwd / "workflow.js"
        script.write_text(textwrap.dedent(source))
        command = [
            "node", str(RUNNER),
            "--script", str(script),
            "--cwd", str(self.cwd),
            "--state-dir", str(self.state_dir),
            "--sandbox", "read-only",
            "--codex-bin", str(self.codex_bin),
            "--codex-home", str(self.codex_home),
            "--args", json.dumps(args or {}, ensure_ascii=False),
        ]
        if model_plan is not None:
            plan_path = self.cwd / "model-plan.json"
            plan_path.write_text(json.dumps(model_plan, ensure_ascii=False))
            command += ["--model-plan", str(plan_path)]
        if resume_from is not None:
            command += ["--resume-from", resume_from]
        child_env = dict(os.environ, FAKE_CODEX_CALLS=str(self.calls_file))
        child_env.update(env or {})
        completed = subprocess.run(command, capture_output=True, text=True, env=child_env)
        lines = [line for line in completed.stdout.splitlines() if line.strip()]
        return completed, json.loads(lines[-1]) if lines else None


class TestProvenanceContract(unittest.TestCase):
    def test_compiler_emits_complete_recomputable_provenance(self):
        fx = RepairFixture()
        calls = fx.root / "router-calls.jsonl"
        fx.router.write_text(textwrap.dedent("""\
            #!/usr/bin/env python3
            import json
            print(json.dumps({
                "route": "DIRECT",
                "model": "gpt-5.6-terra",
                "effort": "medium",
                "model_effort_selectable": True,
                "router_version": "2.0.0",
                "decision_source": "heuristic",
                "evidence_tier": "anecdotal",
            }))
        """))
        fx.router.chmod(0o755)
        fx.spec.write_text(json.dumps({
            "schema_version": "codexchild.routing-spec.v1",
            "surface": "codex",
            "nodes": {
                "worker": {
                    "task": "Bounded worker task",
                    "router_task": "Route a bounded worker task",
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
                }
            },
        }))
        output = fx.root / "compiled-plan.json"
        completed = subprocess.run([
            "python3", str(COMPILER),
            "--router", str(fx.router),
            "--spec", str(fx.spec),
            "--output", str(output),
        ], capture_output=True, text=True, env={**os.environ, "FAKE_ROUTER_CALLS": str(calls)})

        self.assertEqual(completed.returncode, 0, completed.stderr)
        plan = json.loads(output.read_text())
        self.assertEqual(plan["compiler"]["name"], COMPILER_NAME)
        self.assertEqual(plan["compiler"]["version"], "0.3.1")
        self.assertTrue(Path(plan["compiler"]["source"]).is_absolute())
        self.assertEqual(plan["compiler"]["sha256"], hashlib.sha256(COMPILER.read_bytes()).hexdigest())
        self.assertEqual(plan["router"]["version"], "2.0.0")
        self.assertEqual(plan["router"]["sha256"], hashlib.sha256(fx.router.read_bytes()).hexdigest())
        self.assertEqual(plan["source_spec"]["sha256"], hashlib.sha256(fx.spec.read_bytes()).hexdigest())
        node = plan["nodes"]["worker"]
        self.assertEqual(node["recommendation"]["task"], node["task"])
        self.assertEqual(node["recommendation"]["role"], node["role"])
        self.assertEqual(node["recommendation"]["model"], node["model"])
        self.assertEqual(node["recommendation"]["effort"], node["effort"])
        self.assertEqual(node["recommendation_sha256"], canonical_sha(node["recommendation"]))

    def test_minimal_hand_authored_plan_fails_before_codex(self):
        fx = RepairFixture()
        completed, payload = fx.run("""
            export const meta = { name: 'minimal', description: 'reject', phases: [] }
            return await agent('must not execute', { name: 'worker' })
        """, model_plan={
            "schema_version": "codexchild.model-plan.v1",
            "nodes": {"worker": {"model": "gpt-5.6-terra", "effort": "medium"}},
        })
        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual(payload["error"]["code"], "MODEL_PLAN_INVALID")
        self.assertEqual(fx.calls(), [])

    def test_missing_tampered_and_unknown_provenance_fail_before_codex(self):
        mutations = {
            "deleted compiler provenance": lambda fx, plan: plan.pop("compiler"),
            "compiler hash mismatch": lambda fx, plan: plan["compiler"].__setitem__("sha256", "0" * 64),
            "source spec bytes changed": lambda fx, plan: fx.spec.write_text("tampered\n"),
            "recommendation payload changed": lambda fx, plan: plan["nodes"]["worker"]["recommendation"].__setitem__("model", "gpt-5.6-sol"),
            "recommendation hash changed": lambda fx, plan: plan["nodes"]["worker"].__setitem__("recommendation_sha256", "f" * 64),
            "unknown compiler identity": lambda fx, plan: plan["compiler"].__setitem__("name", "unknown-compiler"),
            "unknown router identity": lambda fx, plan: plan["router"].__setitem__("name", "unknown-router"),
        }
        for label, mutate in mutations.items():
            with self.subTest(label=label):
                fx = RepairFixture()
                plan = fx.plan()
                mutate(fx, plan)
                completed, payload = fx.run("""
                    export const meta = { name: 'tamper', description: 'reject', phases: [] }
                    return await agent('must not execute', { name: 'worker' })
                """, model_plan=plan)
                self.assertNotEqual(completed.returncode, 0)
                self.assertEqual(payload["error"]["code"], "MODEL_PLAN_INVALID")
                self.assertEqual(fx.calls(), [])

    def test_plan_entry_must_match_recommendation_and_prototype_lookup_fails(self):
        for mutation in (
            lambda plan: plan["nodes"]["worker"].__setitem__("task", "Different task"),
            lambda plan: plan["nodes"]["worker"].__setitem__("role", "different-role"),
            lambda plan: plan["nodes"]["worker"].__setitem__("model", "gpt-5.6-sol"),
            lambda plan: plan["nodes"]["worker"].__setitem__("effort", "high"),
        ):
            fx = RepairFixture()
            plan = fx.plan()
            mutation(plan)
            completed, payload = fx.run("""
                export const meta = { name: 'mismatch', description: 'reject', phases: [] }
                return await agent('must not execute', { name: 'worker' })
            """, model_plan=plan)
            self.assertNotEqual(completed.returncode, 0)
            self.assertEqual(payload["error"]["code"], "MODEL_PLAN_INVALID")
            self.assertEqual(fx.calls(), [])

        fx = RepairFixture()
        completed, payload = fx.run("""
            export const meta = { name: 'prototype', description: 'reject', phases: [] }
            return await agent('must not execute', { name: 'toString' })
        """, model_plan=fx.compiled_plan())
        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual(payload["error"]["code"], "MODEL_PLAN_NODE_MISSING")
        self.assertEqual(fx.calls(), [])

    def test_coherent_hand_authored_plan_requires_replayable_generation_lineage(self):
        fx = RepairFixture()
        plan = fx.plan()
        self.assertFalse(os.access(fx.router, os.X_OK))
        self.assertNotEqual(json.loads(fx.spec.read_text()).get("schema_version"), "codexchild.routing-spec.v1")

        completed, payload = fx.run("""
            export const meta = { name: 'forged', description: 'reject', phases: [] }
            return await agent('must not execute forged route', { name: 'worker' })
        """, model_plan=plan)

        self.assertNotEqual(completed.returncode, 0)
        self.assertIsNotNone(payload)
        assert payload is not None
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "MODEL_PLAN_INVALID")
        self.assertEqual(fx.calls(), [])

    def test_valid_compiler_output_runs_and_resumes_exactly(self):
        fx = RepairFixture()
        fx.router.write_text(textwrap.dedent("""\
            #!/usr/bin/env python3
            import json
            print(json.dumps({
                "route": "DIRECT",
                "model": "gpt-5.6-terra",
                "effort": "medium",
                "model_effort_selectable": True,
                "router_version": "2.0.0",
                "decision_source": "heuristic",
                "evidence_tier": "anecdotal",
            }))
        """))
        fx.router.chmod(0o755)
        fx.spec.write_text(json.dumps({
            "schema_version": "codexchild.routing-spec.v1",
            "surface": "codex",
            "nodes": {
                "worker": {
                    "task": "Bounded worker task",
                    "router_task": "Route a bounded worker task",
                    "role": "implementation-producer",
                    "axes": {"verifiable": "yes", "failcost": "mid", "volume": "low", "depth": "mid"},
                    "axes_ext": {
                        "handoff_cost": "high", "spec_readiness": "executable",
                        "decomposability": "single", "context_dependency": "high",
                        "verifier_available": "yes",
                    },
                }
            },
        }))
        output = fx.root / "compiled-plan.json"
        compiled = subprocess.run([
            "python3", str(COMPILER), "--router", str(fx.router),
            "--spec", str(fx.spec), "--output", str(output),
        ], capture_output=True, text=True)
        self.assertEqual(compiled.returncode, 0, compiled.stderr)
        plan = json.loads(output.read_text())
        source = """
            export const meta = { name: 'valid', description: 'run and resume', phases: [] }
            return await agent('private bounded prompt', { name: 'worker' })
        """
        first, first_payload = fx.run(source, model_plan=plan)
        self.assertEqual(first.returncode, 0, first.stderr)
        resumed, resumed_payload = fx.run(source, model_plan=plan, resume_from=first_payload["runId"])
        self.assertEqual(resumed.returncode, 0, resumed.stderr)
        self.assertEqual(resumed_payload["cache"], {"hits": 1, "misses": 0})
        self.assertEqual(len(fx.calls()), 1)


class TestPromptLabelContract(unittest.TestCase):
    def test_exact_raw_prompt_label_is_rejected_for_every_label_field(self):
        cases = {
            "name": ("distinctive-raw-prompt-canary", "distinctive-raw-prompt-canary"),
            "task": ("distinctive-raw-prompt-canary", "distinctive-raw-prompt-canary"),
            "role": ("distinctive-raw-prompt-canary", "distinctive-raw-prompt-canary"),
            "model": ("distinctive-raw-prompt-canary", "distinctive-raw-prompt-canary"),
            "effort": ("high", "high"),
        }
        for field, (prompt, label) in cases.items():
            with self.subTest(field=field):
                fx = RepairFixture()
                options = {field: label}
                completed, payload = fx.run("""
                    export const meta = { name: 'labels', description: 'reject equality', phases: [] }
                    return await agent(args.prompt, args.options)
                """, args={"prompt": prompt, "options": options})
                self.assertNotEqual(completed.returncode, 0)
                self.assertEqual(payload["error"]["code"], "AGENT_LABEL_EQUALS_PROMPT")
                self.assertEqual(fx.calls(), [])

    def test_raw_prompt_substring_is_redacted_from_all_public_and_metadata_surfaces(self):
        canary = "V031_RAW_PROMPT_CANARY_7f19d8"
        fx = RepairFixture()
        completed, payload = fx.run("""
            export const meta = { name: 'labels', description: 'redact substrings', phases: [] }
            return await agent(args.prompt, {
              name: `worker-${args.prompt}-name`,
              task: `task-${args.prompt}-task`,
              role: `role-${args.prompt}-role`,
              model: `model-${args.prompt}-model`,
            })
        """, args={"prompt": canary})
        self.assertEqual(completed.returncode, 0, completed.stderr)
        run_dir = Path(payload["runDir"])
        command = next((run_dir / "transcripts").rglob("command.json"))
        node = next((run_dir / "nodes").glob("node-*.json"))
        surfaces = {
            "stderr": completed.stderr,
            "events": (run_dir / "events.jsonl").read_text(),
            "live-status": (run_dir / "live-status.json").read_text(),
            "command": command.read_text(),
            "node": node.read_text(),
            "run": (run_dir / "run.json").read_text(),
            "result": (run_dir / "result.json").read_text(),
        }
        for surface, text in surfaces.items():
            self.assertNotIn(canary, text, surface)
        self.assertIn("[REDACTED]", surfaces["command"])

    def test_invalid_option_error_does_not_echo_raw_prompt_to_result_or_stdout(self):
        canary = "V031_INVALID_EFFORT_RAW_PROMPT_CANARY_4d39b2"
        fx = RepairFixture()
        completed, payload = fx.run("""
            export const meta = { name: 'invalid-option', description: 'redact error', phases: [] }
            return await agent(args.prompt, { effort: args.prompt })
        """, args={"prompt": canary})

        self.assertNotEqual(completed.returncode, 0)
        self.assertIsNotNone(payload)
        assert payload is not None
        self.assertEqual(payload["error"]["code"], "AGENT_OPTIONS_INVALID")
        run_dir = Path(payload["runDir"])
        surfaces = {
            "stdout": completed.stdout,
            "stderr": completed.stderr,
            "run": (run_dir / "run.json").read_text(),
            "result": (run_dir / "result.json").read_text(),
            "events": (run_dir / "events.jsonl").read_text(),
            "live-status": (run_dir / "live-status.json").read_text(),
        }
        for path in (run_dir / "nodes").glob("*.json"):
            surfaces[f"nodes/{path.name}"] = path.read_text()
        for path in (run_dir / "transcripts").glob("*/command.json"):
            surfaces[str(path.relative_to(run_dir))] = path.read_text()
        for surface, text in surfaces.items():
            self.assertNotIn(canary, text, surface)

    def test_short_safe_task_phrase_inside_longer_prompt_is_preserved(self):
        fx = RepairFixture()
        task = "Implement bounded feature"
        prompt = f"{task} using private details that stay out of metadata"
        completed, payload = fx.run("""
            export const meta = { name: 'safe-label', description: 'preserve phrase', phases: [] }
            return await agent(args.prompt, { task: args.task })
        """, args={"prompt": prompt, "task": task})
        self.assertEqual(completed.returncode, 0, completed.stderr)
        node = json.loads(next((Path(payload["runDir"]) / "nodes").glob("node-*.json")).read_text())
        self.assertEqual(node["task"], task)


class TestTrackedAgentContract(unittest.TestCase):
    def test_unawaited_success_fails_closed_after_child_settles(self):
        fx = RepairFixture()
        completed, payload = fx.run("""
            export const meta = { name: 'unawaited-success', description: 'contract', phases: [] }
            agent('unawaited success')
            return { workflow: 'returned early' }
        """)
        self.assertNotEqual(completed.returncode, 0)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "AGENT_RESULT_UNCONSUMED")
        run_dir = Path(payload["runDir"])
        events = [json.loads(line) for line in (run_dir / "events.jsonl").read_text().splitlines()]
        self.assertEqual(events[-1]["event"], "run_end")
        self.assertEqual(events[-1]["status"], "failed")
        self.assertIn("node_end", [event["event"] for event in events[:-1]])
        self.assertEqual(json.loads((run_dir / "run.json").read_text())["status"], "failed")
        self.assertEqual(json.loads((run_dir / "live-status.json").read_text())["status"], "failed")

    def test_unawaited_failure_orders_node_failure_before_terminal_run_failure(self):
        fx = RepairFixture()
        completed, payload = fx.run("""
            export const meta = { name: 'unawaited-failure', description: 'contract', phases: [] }
            agent('unawaited failure')
            return { workflow: 'returned early' }
        """, env={"FAKE_CODEX_FAIL_PROMPT": "unawaited failure"})
        self.assertNotEqual(completed.returncode, 0)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "AGENT_RESULT_UNCONSUMED")
        run_dir = Path(payload["runDir"])
        events = [json.loads(line) for line in (run_dir / "events.jsonl").read_text().splitlines()]
        self.assertEqual(events[-2]["event"], "node_failed")
        self.assertEqual(events[-1]["event"], "run_end")
        self.assertEqual(events[-1]["status"], "failed")
        node = json.loads(next((run_dir / "nodes").glob("node-*.json")).read_text())
        self.assertEqual(node["status"], "failed")
        self.assertEqual(json.loads((run_dir / "run.json").read_text())["status"], "failed")
        self.assertEqual(json.loads((run_dir / "live-status.json").read_text())["status"], "failed")
        self.assertEqual(json.loads((run_dir / "result.json").read_text())["ok"], False)

    def test_awaited_and_parallel_handled_calls_remain_compatible(self):
        fx = RepairFixture()
        completed, payload = fx.run("""
            export const meta = { name: 'handled', description: 'compatibility', phases: [] }
            const awaited = await agent('awaited success')
            const slots = await parallel([
              async () => agent('parallel success'),
              async () => agent('parallel handled failure'),
            ])
            const piped = await pipeline([
              async () => agent('pipeline first'),
              async previous => `${previous}:pipeline second`,
            ])
            return { awaited, slots, piped }
        """, env={"FAKE_CODEX_FAIL_PROMPT": "parallel handled failure"})
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["result"]["slots"], ["fixture response", None])
        self.assertEqual(payload["result"]["piped"], ["fixture response", "fixture response:pipeline second"])

    def test_nested_dynamic_unconsumed_call_settles_before_failed_run_end(self):
        for fail_prompt in (None, "third"):
            with self.subTest(fail_prompt=fail_prompt):
                fx = RepairFixture()
                env = {
                    "FAKE_CODEX_DELAYS": json.dumps({"first": 10, "second": 100, "third": 300}),
                }
                if fail_prompt is not None:
                    env["FAKE_CODEX_FAIL_PROMPT"] = fail_prompt
                completed, payload = fx.run("""
                    export const meta = { name: 'nested-unconsumed', description: 'quiescence', phases: [] }
                    agent('first').then(() => {
                      agent('second').then(() => { agent('third') })
                    })
                    return { workflow: 'returned early' }
                """, env=env)

                self.assertNotEqual(completed.returncode, 0)
                self.assertIsNotNone(payload)
                assert payload is not None
                self.assertFalse(payload["ok"])
                self.assertEqual(payload["error"]["code"], "AGENT_RESULT_UNCONSUMED")
                run_dir = Path(payload["runDir"])
                events = [json.loads(line) for line in (run_dir / "events.jsonl").read_text().splitlines()]
                self.assertEqual(events[-1]["event"], "run_end")
                self.assertEqual(events[-1]["status"], "failed")
                self.assertEqual(json.loads((run_dir / "run.json").read_text())["status"], "failed")
                self.assertEqual(json.loads((run_dir / "live-status.json").read_text())["status"], "failed")

    def test_nested_dynamic_consumed_chain_reaches_quiescence_before_success(self):
        fx = RepairFixture()
        completed, payload = fx.run("""
            export const meta = { name: 'nested-consumed', description: 'quiescence', phases: [] }
            agent('first').then(() => {
              agent('second').then(() => { agent('third').then(() => {}) })
            })
            return { workflow: 'returned early' }
        """, env={
            "FAKE_CODEX_DELAYS": json.dumps({"first": 10, "second": 100, "third": 300}),
        })

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIsNotNone(payload)
        assert payload is not None
        self.assertTrue(payload["ok"])
        run_dir = Path(payload["runDir"])
        events = [json.loads(line) for line in (run_dir / "events.jsonl").read_text().splitlines()]
        self.assertEqual(events[-1]["event"], "run_end")
        self.assertEqual(events[-1]["status"], "success")
        self.assertEqual(len(list((run_dir / "nodes").glob("node-*.json"))), 3)

    def test_deferred_nested_agent_issuance_settles_before_terminal_run_end(self):
        workflows = {
            "promise-tick": """
                agent('first').then(async () => {
                  await Promise.resolve()
                  await agent('late')
                })
            """,
            "parallel-tick": """
                agent('first').then(async () => {
                  await parallel([async () => 1])
                  await agent('late')
                })
            """,
            "nested-promise": """
                agent('first').then(() => {
                  Promise.resolve().then(() => { agent('late').then(() => {}) })
                })
            """,
        }
        for name, body in workflows.items():
            with self.subTest(name=name):
                fx = RepairFixture()
                source = "\n".join((
                    f"export const meta = {{ name: '{name}', description: 'stable quiescence', phases: [] }}",
                    textwrap.dedent(body).strip(),
                    "return { workflow: 'returned early' }",
                ))
                completed, payload = fx.run(source, env={
                    "FAKE_CODEX_DELAYS": json.dumps({"first": 10, "late": 100}),
                })

                self.assertEqual(completed.returncode, 0, completed.stderr)
                self.assertIsNotNone(payload)
                assert payload is not None
                self.assertTrue(payload["ok"])
                run_dir = Path(payload["runDir"])
                events = [json.loads(line) for line in (run_dir / "events.jsonl").read_text().splitlines()]
                self.assertEqual(len(fx.calls()), 2)
                self.assertEqual(len(list((run_dir / "nodes").glob("node-*.json"))), 2)
                self.assertEqual(events[-1]["event"], "run_end")
                self.assertEqual(events[-1]["status"], "success")

    def test_deferred_agent_callback_failure_is_durable_and_terminal(self):
        fx = RepairFixture()
        completed, payload = fx.run("""
            export const meta = { name: 'deferred-failure', description: 'stable quiescence', phases: [] }
            agent('first').then(async () => {
              await parallel([async () => 1])
              await agent('late')
            })
            return { workflow: 'returned early' }
        """, env={
            "FAKE_CODEX_DELAYS": json.dumps({"first": 10, "late": 100}),
            "FAKE_CODEX_FAIL_PROMPT": "late",
        })

        self.assertNotEqual(completed.returncode, 0)
        self.assertIsNotNone(payload)
        assert payload is not None
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "AGENT_CALLBACK_FAILED")
        run_dir = Path(payload["runDir"])
        events = [json.loads(line) for line in (run_dir / "events.jsonl").read_text().splitlines()]
        self.assertEqual(len(fx.calls()), 2)
        self.assertEqual(len(list((run_dir / "nodes").glob("node-*.json"))), 2)
        self.assertEqual(events[-2]["event"], "node_failed")
        self.assertEqual(events[-1]["event"], "run_end")
        self.assertEqual(events[-1]["status"], "failed")
        self.assertFalse(json.loads((run_dir / "result.json").read_text())["ok"])


if __name__ == "__main__":
    unittest.main()
