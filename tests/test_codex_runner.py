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

class RunnerFixture:
    def __init__(self):
        self.root = Path(tempfile.mkdtemp(prefix="graph-run-codex-test-"))
        self.cwd = self.root / "work tree"
        self.cwd.mkdir()
        self.state_dir = self.cwd / "state"
        self.codex_home = self.root / "canonical codex home"
        self.codex_home.mkdir()
        self.calls_file = self.root / "codex-calls.jsonl"
        self.router_source = self.root / "router.py"
        self.router_source.write_text("# deterministic router fixture\n")
        self.routing_spec = self.root / "routing-spec.json"
        self.routing_spec.write_text('{"fixture":true}\n')
        fake_dir = self.root / "fake bin"
        fake_dir.mkdir()
        self.codex_bin = fake_dir / "codex"
        self.codex_bin.write_text(textwrap.dedent("""\
            #!/usr/bin/env node
            const fs = require('node:fs')
            const argv = process.argv.slice(2)
            fs.appendFileSync(process.env.FAKE_CODEX_CALLS, JSON.stringify({
              argv,
              codexHome: process.env.CODEX_HOME,
            }) + '\\n')
            const exitCode = Number(process.env.FAKE_CODEX_EXIT || 0)
            if (exitCode) process.exit(exitCode)
            const lastIndex = argv.indexOf('--output-last-message')
            if (lastIndex < 0 || !argv[lastIndex + 1]) process.exit(91)
            const schemaIndex = argv.indexOf('--output-schema')
            let output = process.env.FAKE_CODEX_TEXT || 'plain fake response'
            if (schemaIndex >= 0) {
              output = process.env.FAKE_CODEX_OUTPUT || '{"pass":true,"note":"structured"}'
            }
            const events = JSON.parse(process.env.FAKE_CODEX_EVENTS || '[]')
            for (const event of events) process.stdout.write(JSON.stringify(event) + '\\n')
            if (process.env.FAKE_CODEX_MALFORMED === '1') output = '{not-json'
            fs.writeFileSync(argv[lastIndex + 1], output)
        """))
        self.codex_bin.chmod(0o755)

    def calls(self):
        if not self.calls_file.exists():
            return []
        return [json.loads(line) for line in self.calls_file.read_text().splitlines()]

    def model_plan(self, nodes):
        routes = {}
        spec_nodes = {}
        for name, entry in nodes.items():
            task = entry.get("task", f"Task for {name}")
            role = entry.get("role", "worker")
            model = entry["model"]
            effort = entry["effort"]
            router_task = f"Route fixture node {name}"
            routes[router_task] = {
                "model": model,
                "effort": effort,
            }
            spec_nodes[name] = {
                "task": task,
                "router_task": router_task,
                "role": role,
                "axes": {
                    "verifiable": "yes", "failcost": "mid",
                    "volume": "low", "depth": "mid",
                },
                "axes_ext": {
                    "handoff_cost": "high", "spec_readiness": "executable",
                    "decomposability": "single", "context_dependency": "high",
                    "verifier_available": "yes",
                },
                "optimization_goal": "quality",
            }
        self.router_source.write_text(textwrap.dedent(f"""\
            #!/usr/bin/env python3
            import json
            import sys
            routes = json.loads({json.dumps(routes)!r})
            route = routes[sys.argv[2]]
            print(json.dumps({{
                "route": "DIRECT",
                "model": route["model"],
                "effort": route["effort"],
                "model_effort_selectable": True,
                "router_version": "2.0.0",
                "decision_source": "heuristic",
                "evidence_tier": "anecdotal",
            }}))
        """))
        self.router_source.chmod(0o755)
        self.routing_spec.write_text(json.dumps({
            "schema_version": "codexchild.routing-spec.v1",
            "surface": "codex",
            "nodes": spec_nodes,
        }, ensure_ascii=False))
        output = self.root / "compiled-model-plan.json"
        completed = subprocess.run([
            "python3", str(COMPILER),
            "--router", str(self.router_source),
            "--spec", str(self.routing_spec),
            "--output", str(output),
        ], capture_output=True, text=True)
        if completed.returncode != 0:
            raise AssertionError(completed.stderr)
        return json.loads(output.read_text())

    def run(
        self,
        source,
        *,
        args=None,
        args_file=False,
        resume_from=None,
        model_plan=None,
        env=None,
    ):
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
        ]
        if args_file:
            args_path = self.cwd / "args.json"
            args_path.write_text(json.dumps(args or {}, ensure_ascii=False))
            command += ["--args-file", str(args_path)]
        else:
            command += ["--args", json.dumps(args or {}, ensure_ascii=False)]
        if resume_from:
            command += ["--resume-from", resume_from]
        if model_plan is not None:
            model_plan_path = self.cwd / "model-plan.json"
            model_plan_path.write_text(json.dumps(model_plan, ensure_ascii=False))
            command += ["--model-plan", str(model_plan_path)]
        child_env = dict(os.environ, FAKE_CODEX_CALLS=str(self.calls_file))
        child_env.update(env or {})
        completed = subprocess.run(command, capture_output=True, text=True, env=child_env)
        lines = [line for line in completed.stdout.splitlines() if line.strip()]
        payload = json.loads(lines[-1]) if lines else None
        return completed, payload


class TestCodexRunner(unittest.TestCase):
    def test_asymmetric_observation_never_marks_unverified_requested_axis_observed(self):
        cases = (
            (
                "model: 'gpt-5.6-terra',",
                {"type": "thread.started", "reasoning_effort": "medium"},
                ("gpt-5.6-terra", None, None, "medium"),
            ),
            (
                "effort: 'medium',",
                {"type": "thread.started", "model": "gpt-5.6-terra"},
                (None, "medium", "gpt-5.6-terra", None),
            ),
        )
        for option_line, provider_event, expected in cases:
            with self.subTest(option_line=option_line):
                fx = RunnerFixture()
                completed, payload = fx.run(f"""
                    export const meta = {{ name: 'asymmetric', description: 'evidence', phases: [] }}
                    return await agent('observe one axis', {{
                      name: 'asymmetric',
                      task: 'Observe one runtime axis',
                      role: 'probe',
                      {option_line}
                    }})
                """, env={"FAKE_CODEX_EVENTS": json.dumps([provider_event])})

                self.assertEqual(completed.returncode, 0, completed.stderr)
                self.assertIsInstance(payload, dict)
                assert isinstance(payload, dict)
                run_dir = Path(payload["runDir"])
                node = json.loads(next((run_dir / "nodes").glob("node-*.json")).read_text())
                actual = (
                    node["model_requested"],
                    node["effort_requested"],
                    node["model_observed"],
                    node["effort_observed"],
                )
                self.assertEqual(actual, expected)
                self.assertEqual(node["observation_status"], "requested_not_verified")
                self.assertIn("MODEL_REQ\tEFFORT_REQ\tMODEL_OBS\tEFFORT_OBS\tOBS_STATUS", completed.stderr)

    def test_requested_observed_mismatch_is_explicit_and_live_view_keeps_both(self):
        fx = RunnerFixture()
        provider_events = [{
            "type": "thread.started",
            "model": "gpt-5.6-luna",
            "reasoning_effort": "high",
        }]
        completed, payload = fx.run("""
            export const meta = { name: 'mismatch', description: 'route evidence', phases: [] }
            return await agent('observe mismatch', {
              name: 'mismatch',
              task: 'Observe requested and resolved route',
              role: 'probe',
              model: 'gpt-5.6-terra',
              effort: 'medium',
            })
        """, env={"FAKE_CODEX_EVENTS": json.dumps(provider_events)})

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIsInstance(payload, dict)
        assert isinstance(payload, dict)
        run_dir = Path(payload["runDir"])
        node = json.loads(next((run_dir / "nodes").glob("node-*.json")).read_text())
        self.assertEqual(node["model_requested"], "gpt-5.6-terra")
        self.assertEqual(node["effort_requested"], "medium")
        self.assertEqual(node["model_observed"], "gpt-5.6-luna")
        self.assertEqual(node["effort_observed"], "high")
        self.assertEqual(node["observation_status"], "observed_mismatch")
        self.assertIn(
            "gpt-5.6-terra\tmedium\tgpt-5.6-luna\thigh\tobserved_mismatch",
            completed.stderr,
        )

    def test_model_plan_rejects_inherited_object_property_as_node_name(self):
        fx = RunnerFixture()
        plan = fx.model_plan({
                "worker": {"model": "gpt-5.6-terra", "effort": "medium"}
        })
        completed, payload = fx.run("""
            export const meta = { name: 'prototype', description: 'plan lookup', phases: [] }
            return await agent('must not execute', { name: 'toString' })
        """, model_plan=plan)

        self.assertNotEqual(completed.returncode, 0)
        self.assertIsInstance(payload, dict)
        assert isinstance(payload, dict)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "MODEL_PLAN_NODE_MISSING")
        self.assertEqual(fx.calls(), [])

    def test_model_is_observed_only_when_provider_event_reports_it(self):
        fx = RunnerFixture()
        provider_events = [{
            "type": "thread.started",
            "model": "gpt-5.6-terra",
            "reasoning_effort": "medium",
        }]
        completed, payload = fx.run("""
            export const meta = { name: 'observed', description: 'runtime evidence', phases: [] }
            return await agent('observe route', {
              name: 'implementation',
              task: 'Implement bounded feature',
              role: 'implementation-producer',
              model: 'gpt-5.6-terra',
              effort: 'medium',
            })
        """, env={"FAKE_CODEX_EVENTS": json.dumps(provider_events)})

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIsInstance(payload, dict)
        assert isinstance(payload, dict)
        run_dir = Path(payload["runDir"])
        node = json.loads(next((run_dir / "nodes").glob("node-*.json")).read_text())
        self.assertEqual(node["model_requested"], "gpt-5.6-terra")
        self.assertEqual(node["effort_requested"], "medium")
        self.assertEqual(node["model_observed"], "gpt-5.6-terra")
        self.assertEqual(node["effort_observed"], "medium")
        self.assertEqual(node["observation_status"], "observed")
        activity = [
            json.loads(line)
            for line in (run_dir / "events.jsonl").read_text().splitlines()
            if json.loads(line)["event"] == "node_activity"
        ]
        self.assertEqual(activity[0]["model_observed"], "gpt-5.6-terra")
        self.assertEqual(activity[0]["effort_observed"], "medium")

    def test_live_view_events_and_atomic_status_do_not_leak_prompt_or_child_text(self):
        fx = RunnerFixture()
        prompt = "private prompt must stay out of live surfaces"
        child_text = "private child answer must stay out of live surfaces"
        plan = fx.model_plan({
                "implementation": {
                    "task": "Implement bounded feature",
                    "role": "implementation-producer",
                    "model": "gpt-5.6-terra",
                    "effort": "medium",
                }
        })
        provider_events = [
            {"type": "thread.started", "thread_id": "thread-test"},
            {"type": "turn.started"},
            {"type": "item.completed", "item": {"type": "agent_message", "text": child_text}},
            {"type": "turn.completed", "usage": {"input_tokens": 21, "output_tokens": 7}},
        ]
        completed, payload = fx.run("""
            export const meta = { name: 'live', description: 'status', phases: ['Build'] }
            return await agent(args.prompt, {
              name: 'implementation',
              task: 'Implement bounded feature',
              role: 'implementation-producer',
              phase: 'Build',
            })
        """, args={"prompt": prompt}, model_plan=plan, env={
            "FAKE_CODEX_EVENTS": json.dumps(provider_events),
            "FAKE_CODEX_TEXT": child_text,
        })

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIsInstance(payload, dict)
        assert isinstance(payload, dict)
        run_dir = Path(payload["runDir"])
        events_file = run_dir / "events.jsonl"
        status_file = run_dir / "live-status.json"
        self.assertTrue(events_file.is_file())
        self.assertTrue(status_file.is_file())
        events = [json.loads(line) for line in events_file.read_text().splitlines()]
        self.assertTrue(all(event["schema_version"] == "codexchild.events.v1" for event in events))
        self.assertEqual([event["sequence"] for event in events], list(range(1, len(events) + 1)))
        event_names = [event["event"] for event in events]
        self.assertIn("node_queued", event_names)
        self.assertIn("node_start", event_names)
        self.assertEqual(event_names.count("node_activity"), len(provider_events))
        self.assertIn("node_end", event_names)
        activity = [event for event in events if event["event"] == "node_activity"]
        self.assertEqual(activity[2]["item_type"], "agent_message")
        self.assertNotIn("text", activity[2])

        status = json.loads(status_file.read_text())
        self.assertEqual(status["schema_version"], "codexchild.live-status.v1")
        self.assertEqual(status["status"], "success")
        node = next(iter(status["nodes"].values()))
        self.assertEqual(node["status"], "done")
        self.assertEqual(node["task"], "Implement bounded feature")
        self.assertEqual(node["role"], "implementation-producer")
        self.assertEqual(node["model_requested"], "gpt-5.6-terra")
        self.assertEqual(node["effort_requested"], "medium")
        self.assertEqual(node["observation_status"], "requested_not_verified")
        self.assertGreaterEqual(node["elapsed_ms"], 0)
        self.assertEqual(list(run_dir.glob(".live-status*.tmp")), [])

        persisted_live_text = events_file.read_text() + status_file.read_text() + completed.stderr
        self.assertNotIn(prompt, persisted_live_text)
        self.assertNotIn(child_text, persisted_live_text)
        self.assertIn("CodexChild Run", completed.stderr)
        self.assertIn("Implement bounded feature", completed.stderr)
        self.assertIn("gpt-5.6-terra", completed.stderr)
        self.assertIn("medium", completed.stderr)
        self.assertIn("done", completed.stderr)

    def test_resume_misses_when_model_plan_model_or_effort_changes(self):
        fx = RunnerFixture()
        source = """
            export const meta = { name: 'model-cache', description: 'routing cache', phases: [] }
            return await agent('same prompt', { name: 'worker' })
        """

        def plan(model, effort):
            return fx.model_plan({"worker": {"model": model, "effort": effort}})

        first, first_payload = fx.run(source, model_plan=plan("gpt-5.6-terra", "medium"))
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIsInstance(first_payload, dict)
        assert isinstance(first_payload, dict)
        self.assertEqual(len(fx.calls()), 1)

        same, same_payload = fx.run(
            source,
            model_plan=plan("gpt-5.6-terra", "medium"),
            resume_from=first_payload["runId"],
        )
        self.assertEqual(same.returncode, 0, same.stderr)
        self.assertIsInstance(same_payload, dict)
        assert isinstance(same_payload, dict)
        self.assertEqual(same_payload["cache"], {"hits": 1, "misses": 0})
        self.assertEqual(len(fx.calls()), 1)

        changed, changed_payload = fx.run(
            source,
            model_plan=plan("gpt-5.6-sol", "high"),
            resume_from=first_payload["runId"],
        )
        self.assertEqual(changed.returncode, 0, changed.stderr)
        self.assertIsInstance(changed_payload, dict)
        assert isinstance(changed_payload, dict)
        self.assertEqual(changed_payload["cache"], {"hits": 0, "misses": 1})
        self.assertEqual(len(fx.calls()), 2, "changed model or effort must execute again")

    def test_model_plan_binds_model_effort_and_safe_labels(self):
        fx = RunnerFixture()
        plan = fx.model_plan({
                "implementation": {
                    "task": "Implement the bounded feature",
                    "role": "implementation-producer",
                    "model": "gpt-5.6-terra",
                    "effort": "medium",
                }
        })
        completed, payload = fx.run("""
            export const meta = { name: 'model-plan', description: 'routing', phases: [] }
            return await agent('private prompt body', {
              name: 'implementation',
              task: 'Implement the bounded feature',
              role: 'implementation-producer',
            })
        """, model_plan=plan)

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIsInstance(payload, dict)
        assert isinstance(payload, dict)
        self.assertTrue(payload["ok"])
        calls = fx.calls()
        self.assertEqual(len(calls), 1)
        argv = calls[0]["argv"]
        self.assertIn("--json", argv)
        self.assertEqual(argv[argv.index("--model") + 1], "gpt-5.6-terra")
        self.assertEqual(argv[argv.index("-c") + 1], 'model_reasoning_effort="medium"')

        run_dir = Path(payload["runDir"])
        run_meta = json.loads((run_dir / "run.json").read_text())
        self.assertRegex(run_meta["modelPlanHash"], r"^[0-9a-f]{64}$")
        self.assertTrue(Path(run_meta["modelPlan"]).samefile(run_dir / "model-plan.json"))
        self.assertEqual(
            run_meta["modelPlanHash"],
            hashlib.sha256((run_dir / "model-plan.json").read_bytes()).hexdigest(),
        )
        node = json.loads(next((run_dir / "nodes").glob("node-*.json")).read_text())
        self.assertEqual(node["name"], "implementation")
        self.assertEqual(node["task"], "Implement the bounded feature")
        self.assertEqual(node["role"], "implementation-producer")
        self.assertEqual(node["model_requested"], "gpt-5.6-terra")
        self.assertEqual(node["effort_requested"], "medium")
        self.assertEqual(node["observation_status"], "requested_not_verified")

    def test_top_level_await_return_and_pure_literal_meta(self):
        fx = RunnerFixture()
        completed, payload = fx.run("""
            export const meta = {
              name: 'literal-meta',
              description: 'top-level await and return',
              phases: ['one'],
            }
            const value = await Promise.resolve(args.value + 1)
            return { value }
        """, args={"value": 40})
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["result"], {"value": 41})
        self.assertEqual(fx.calls(), [])

    def test_args_file_transport(self):
        fx = RunnerFixture()
        completed, payload = fx.run("""
            export const meta = { name: 'args-file', description: 'json input', phases: [] }
            return { text: args.text, count: args.items.length }
        """, args={"text": "파일 입력", "items": [1, 2, 3]}, args_file=True)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(payload["result"], {"text": "파일 입력", "count": 3})

    def test_structured_agent_transport_preserves_prompt_exactly(self):
        fx = RunnerFixture()
        prompt = "cost is $5; `literal`; quote ' and \"double\"\nsecond line $(never-run)"
        completed, payload = fx.run("""
            export const meta = { name: 'agent', description: 'structured', phases: [] }
            const schema = {
              type: 'object',
              required: ['pass', 'note'],
              properties: { pass: { type: 'boolean' }, note: { type: 'string' } },
            }
            const value = await agent(args.prompt, { schema, phase: 'Judge' })
            return { value }
        """, args={"prompt": prompt})
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(payload["result"]["value"], {"pass": True, "note": "structured"})
        calls = fx.calls()
        self.assertEqual(len(calls), 1)
        argv = calls[0]["argv"]
        self.assertEqual(argv[0], "exec")
        self.assertIn("--ephemeral", argv)
        self.assertEqual(argv[argv.index("--sandbox") + 1], "read-only")
        self.assertEqual(argv[argv.index("-C") + 1], str(fx.cwd.resolve()))
        schema_path = Path(argv[argv.index("--output-schema") + 1])
        self.assertTrue(schema_path.is_file())
        transported_schema = json.loads(schema_path.read_text())
        self.assertIs(transported_schema["additionalProperties"], False)
        self.assertTrue(Path(argv[argv.index("--output-last-message") + 1]).is_file())
        self.assertEqual(argv[-1], prompt)
        self.assertEqual(calls[0]["codexHome"], str(fx.codex_home.resolve()))

    def test_parallel_nulls_thrown_slot_and_pipeline_is_sequential(self):
        fx = RunnerFixture()
        completed, payload = fx.run("""
            export const meta = { name: 'flow', description: 'ordering', phases: [] }
            const order = []
            const piped = await pipeline([
              async () => { order.push('first'); return 2 },
              async previous => { order.push(`second:${previous}`); return previous + 3 },
            ])
            const values = await parallel([
              async () => 'left',
              async () => { throw new Error('slot failed') },
              async () => 'right',
            ])
            return { order, piped, values }
        """)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(payload["result"], {
            "order": ["first", "second:2"],
            "piped": [2, 5],
            "values": ["left", None, "right"],
        })

    def test_durable_run_artifacts_and_redacted_command_metadata(self):
        fx = RunnerFixture()
        secretish_prompt = "prompt-body-must-not-appear-in-command-metadata"
        completed, payload = fx.run("""
            export const meta = { name: 'files', description: 'durability', phases: [] }
            phase('Make')
            log('started')
            const response = await agent(args.prompt)
            return { response }
        """, args={"prompt": secretish_prompt})
        self.assertEqual(completed.returncode, 0, completed.stderr)
        run_dir = Path(payload["runDir"])
        transcript_dir = Path(payload["transcriptDir"])
        self.assertTrue(payload["runId"].startswith("gr_"))
        for path in (
            run_dir / "journal.jsonl",
            run_dir / "result.json",
            run_dir / "run.json",
            run_dir / "cache.jsonl",
        ):
            self.assertTrue(path.is_file(), path)
        self.assertTrue(any((run_dir / "nodes").glob("node-*.json")))
        command_files = list(transcript_dir.rglob("command.json"))
        self.assertEqual(len(command_files), 1)
        command_text = command_files[0].read_text()
        self.assertNotIn(secretish_prompt, command_text)
        self.assertIn("sha256:", command_text)
        run_meta = json.loads((run_dir / "run.json").read_text())
        self.assertRegex(run_meta["scriptHash"], r"^[0-9a-f]{64}$")
        self.assertRegex(run_meta["argsHash"], r"^[0-9a-f]{64}$")
        self.assertEqual(run_meta["runnerVersion"], "0.3.1")
        self.assertEqual(run_meta["runnerHash"], hashlib.sha256(RUNNER.read_bytes()).hexdigest())
        node = json.loads(next((run_dir / "nodes").glob("node-*.json")).read_text())
        self.assertEqual(node["signature"]["runnerHash"], run_meta["runnerHash"])
        self.assertEqual(node["signature"]["runnerVersion"], run_meta["runnerVersion"])

    def test_resume_exact_hit_and_changed_args_miss(self):
        fx = RunnerFixture()
        source = """
            export const meta = { name: 'resume', description: 'cache', phases: [] }
            const value = await agent('same prompt', {
              schema: { type: 'object', required: ['pass'], properties: { pass: { type: 'boolean' } } },
            })
            return { input: args.input, value }
        """
        first, first_payload = fx.run(source, args={"input": 1})
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(len(fx.calls()), 1)

        resumed, resumed_payload = fx.run(source, args={"input": 1}, resume_from=first_payload["runId"])
        self.assertEqual(resumed.returncode, 0, resumed.stderr)
        self.assertEqual(len(fx.calls()), 1, "exact resume should not call Codex")
        self.assertEqual(resumed_payload["cache"], {"hits": 1, "misses": 0})

        changed, changed_payload = fx.run(source, args={"input": 2}, resume_from=first_payload["runId"])
        self.assertEqual(changed.returncode, 0, changed.stderr)
        self.assertEqual(len(fx.calls()), 2, "changed input must execute again")
        self.assertEqual(changed_payload["cache"], {"hits": 0, "misses": 1})

    def test_child_nonzero_fails_closed(self):
        fx = RunnerFixture()
        completed, payload = fx.run("""
            export const meta = { name: 'failure', description: 'child nonzero', phases: [] }
            return await agent('fail directly')
        """, env={"FAKE_CODEX_EXIT": "7"})
        self.assertNotEqual(completed.returncode, 0)
        self.assertIsInstance(payload, dict)
        assert isinstance(payload, dict)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "CODEX_CHILD_FAILED")
        self.assertEqual(len(fx.calls()), 1)
        node = json.loads(next((Path(payload["runDir"]) / "nodes").glob("node-*.json")).read_text())
        self.assertEqual(node["status"], "failed")
        cache = [json.loads(line) for line in (Path(payload["runDir"]) / "cache.jsonl").read_text().splitlines()]
        self.assertEqual(cache[0]["status"], "miss_failed")
        live_status = json.loads((Path(payload["runDir"]) / "live-status.json").read_text())
        self.assertEqual(live_status["status"], "failed")
        self.assertEqual(next(iter(live_status["nodes"].values()))["status"], "failed")
        events = [
            json.loads(line)
            for line in (Path(payload["runDir"]) / "events.jsonl").read_text().splitlines()
        ]
        self.assertIn("node_failed", [event["event"] for event in events])

    def test_malformed_structured_output_fails_closed(self):
        fx = RunnerFixture()
        completed, payload = fx.run("""
            export const meta = { name: 'failure', description: 'bad json', phases: [] }
            return await agent('bad structured', {
              schema: { type: 'object', required: ['pass'], properties: { pass: { type: 'boolean' } } },
            })
        """, env={"FAKE_CODEX_MALFORMED": "1"})
        self.assertNotEqual(completed.returncode, 0)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "STRUCTURED_OUTPUT_INVALID")
        node = json.loads(next((Path(payload["runDir"]) / "nodes").glob("node-*.json")).read_text())
        self.assertEqual(node["error"]["code"], "STRUCTURED_OUTPUT_INVALID")
        cache = [json.loads(line) for line in (Path(payload["runDir"]) / "cache.jsonl").read_text().splitlines()]
        self.assertEqual(cache[0]["status"], "miss_failed")

    def test_check_script_rejection_prevents_agent_execution(self):
        fx = RunnerFixture()
        completed, payload = fx.run("""
            const value = await agent('must never execute')
            return value
        """)
        self.assertNotEqual(completed.returncode, 0)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "DRY_CHECK_FAILED")
        self.assertEqual(fx.calls(), [])


if __name__ == "__main__":
    unittest.main()
