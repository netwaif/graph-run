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
            const counterFile = process.env.FAKE_CODEX_CALLS + '.n'
            let n = 0
            try { n = Number(fs.readFileSync(counterFile, 'utf8')) || 0 } catch {}
            fs.writeFileSync(counterFile, String(n + 1))
            const outputs = JSON.parse(process.env.FAKE_CODEX_OUTPUTS || '[]')
            let output = process.env.FAKE_CODEX_TEXT || 'plain fake response'
            if (schemaIndex >= 0) {
              output = process.env.FAKE_CODEX_OUTPUT || '{"pass":true,"note":"structured"}'
              if (outputs[n] !== undefined) {
                output = typeof outputs[n] === 'string' ? outputs[n] : JSON.stringify(outputs[n])
              }
            }
            const events = JSON.parse(process.env.FAKE_CODEX_EVENTS || '[]')
            for (const event of events) process.stdout.write(JSON.stringify(event) + '\\n')
            if (process.env.FAKE_CODEX_MALFORMED === '1') output = '{not-json'
            fs.writeFileSync(argv[lastIndex + 1], output)
        """))
        self.codex_bin.chmod(0o755)
        self.grok_calls_file = self.root / "grok-calls.jsonl"
        self.grok_bin = fake_dir / "grok"
        self.grok_bin.write_text(textwrap.dedent("""\
            #!/usr/bin/env node
            const fs = require('node:fs')
            const argv = process.argv.slice(2)
            fs.appendFileSync(process.env.FAKE_GROK_CALLS, JSON.stringify({
              argv,
            }) + '\\n')
            const exitCode = Number(process.env.FAKE_GROK_EXIT || 0)
            if (exitCode) process.exit(exitCode)
            const promptIndex = argv.indexOf('--prompt-file')
            if (promptIndex < 0 || !argv[promptIndex + 1] || !fs.existsSync(argv[promptIndex + 1])) process.exit(92)
            const counterFile = process.env.FAKE_CODEX_CALLS + '.n'
            let n = 0
            try { n = Number(fs.readFileSync(counterFile, 'utf8')) || 0 } catch {}
            fs.writeFileSync(counterFile, String(n + 1))
            const outputs = JSON.parse(process.env.FAKE_CODEX_OUTPUTS || '[]')
            let output = process.env.FAKE_GROK_OUTPUT || process.env.FAKE_GROK_TEXT || '{"pass":true,"note":"structured"}'
            if (outputs[n] !== undefined) output = typeof outputs[n] === 'string' ? outputs[n] : JSON.stringify(outputs[n])
            process.stdout.write(output + '\\n')
        """))
        self.grok_bin.chmod(0o755)
        self.claude_calls_file = self.root / "claude-calls.jsonl"
        self.claude_bin = fake_dir / "claude"
        self.claude_bin.write_text(textwrap.dedent("""\
            #!/usr/bin/env node
            const fs = require('node:fs')
            const argv = process.argv.slice(2)
            fs.appendFileSync(process.env.FAKE_CLAUDE_CALLS, JSON.stringify({ argv }) + '\\n')
            if (Number(process.env.FAKE_CLAUDE_EXIT || 0)) process.exit(Number(process.env.FAKE_CLAUDE_EXIT))
            const counterFile = process.env.FAKE_CODEX_CALLS + '.n'
            let n = 0
            try { n = Number(fs.readFileSync(counterFile, 'utf8')) || 0 } catch {}
            fs.writeFileSync(counterFile, String(n + 1))
            const outputs = JSON.parse(process.env.FAKE_CODEX_OUTPUTS || '[]')
            let output = process.env.FAKE_CLAUDE_OUTPUT || '{"pass":true,"note":"structured"}'
            if (outputs[n] !== undefined) output = typeof outputs[n] === 'string' ? outputs[n] : JSON.stringify(outputs[n])
            process.stdout.write(output + '\\n')
        """))
        self.claude_bin.chmod(0o755)
        self.gemini_calls_file = self.root / "gemini-calls.jsonl"
        self.gemini_bin = fake_dir / "gemini"
        self.gemini_bin.write_text(textwrap.dedent("""\
            #!/usr/bin/env node
            const fs = require('node:fs')
            const argv = process.argv.slice(2)
            fs.appendFileSync(process.env.FAKE_GEMINI_CALLS, JSON.stringify({ argv }) + '\\n')
            if (Number(process.env.FAKE_GEMINI_EXIT || 0)) process.exit(Number(process.env.FAKE_GEMINI_EXIT))
            const counterFile = process.env.FAKE_CODEX_CALLS + '.n'
            let n = 0
            try { n = Number(fs.readFileSync(counterFile, 'utf8')) || 0 } catch {}
            fs.writeFileSync(counterFile, String(n + 1))
            const outputs = JSON.parse(process.env.FAKE_CODEX_OUTPUTS || '[]')
            let output = process.env.FAKE_GEMINI_OUTPUT || '{"pass":true,"note":"structured"}'
            if (outputs[n] !== undefined) output = typeof outputs[n] === 'string' ? outputs[n] : JSON.stringify(outputs[n])
            process.stdout.write(output + '\\n')
        """))
        self.gemini_bin.chmod(0o755)

    def calls(self):
        if not self.calls_file.exists():
            return []
        return [json.loads(line) for line in self.calls_file.read_text().splitlines()]

    def grok_calls(self):
        if not self.grok_calls_file.exists():
            return []
        return [json.loads(line) for line in self.grok_calls_file.read_text().splitlines()]

    def claude_calls(self):
        if not self.claude_calls_file.exists():
            return []
        return [json.loads(line) for line in self.claude_calls_file.read_text().splitlines()]

    def gemini_calls(self):
        if not self.gemini_calls_file.exists():
            return []
        return [json.loads(line) for line in self.gemini_calls_file.read_text().splitlines()]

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
        extra_cli=None,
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
            "--grok-bin", str(self.grok_bin),
            "--claude-bin", str(self.claude_bin),
            "--gemini-bin", str(self.gemini_bin),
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
        if extra_cli:
            command += list(extra_cli)
        child_env = dict(
            os.environ,
            FAKE_CODEX_CALLS=str(self.calls_file),
            FAKE_GROK_CALLS=str(self.grok_calls_file),
            FAKE_CLAUDE_CALLS=str(self.claude_calls_file),
            FAKE_GEMINI_CALLS=str(self.gemini_calls_file),
        )
        child_env.update(env or {})
        completed = subprocess.run(command, capture_output=True, text=True, env=child_env)
        lines = [line for line in completed.stdout.splitlines() if line.strip()]
        payload = json.loads(lines[-1]) if lines else None
        return completed, payload

    def run_async(self, source, *, args=None, env=None, extra_cli=None):
        """Popen variant — 러너가 도는 동안 파일 부수효과를 관찰할 때 쓴다."""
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
            "--grok-bin", str(self.grok_bin),
            "--claude-bin", str(self.claude_bin),
            "--gemini-bin", str(self.gemini_bin),
            "--args", json.dumps(args or {}, ensure_ascii=False),
        ]
        if extra_cli:
            command += list(extra_cli)
        child_env = dict(
            os.environ,
            FAKE_CODEX_CALLS=str(self.calls_file),
            FAKE_GROK_CALLS=str(self.grok_calls_file),
            FAKE_CLAUDE_CALLS=str(self.claude_calls_file),
            FAKE_GEMINI_CALLS=str(self.gemini_calls_file),
        )
        child_env.update(env or {})
        return subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=child_env)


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
        node = next(value for value in status["nodes"].values() if value.get("kind") == "agent")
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

    def test_live_status_seeds_lifecycle_nodes_as_selectable(self):
        fx = RunnerFixture()
        completed, payload = fx.run("""
            export const meta = { name: 'lifecycle', description: 'seed', phases: [] }
            return await agent('do work', {
              name: 'worker',
              task: 'Do work',
              role: 'worker',
            })
        """)
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        self.assertIsInstance(payload, dict)
        assert isinstance(payload, dict)
        run_dir = Path(payload["runDir"])
        status = json.loads((run_dir / "live-status.json").read_text())
        ids = list(status["nodes"])
        self.assertEqual(ids[:4], ["FIT", "DESIGN", "OWNER_GATE", "SCAFFOLD"])
        for node_id in ids[:4]:
            node = status["nodes"][node_id]
            self.assertEqual(node["kind"], "lifecycle")
            self.assertIs(node["selectable"], True)
            self.assertEqual(node["node_id"], node_id)
            self.assertEqual(node["status"], "pending")
        agents = [node for node in status["nodes"].values() if node.get("kind") == "agent"]
        self.assertEqual(len(agents), 1)
        self.assertEqual(agents[0]["name"], "worker")
        self.assertIs(agents[0]["selectable"], True)
        events = [json.loads(line) for line in (run_dir / "events.jsonl").read_text().splitlines()]
        names = [event["event"] for event in events]
        self.assertIn("lifecycle_seed", names)
        self.assertLess(names.index("lifecycle_seed"), names.index("node_start"))
        seed = next(event for event in events if event["event"] == "lifecycle_seed")
        self.assertEqual(seed["node_ids"], ["FIT", "DESIGN", "OWNER_GATE", "SCAFFOLD"])

    def test_require_lifecycle_blocks_execution_nodes_until_owner_pass(self):
        fx = RunnerFixture()
        completed, payload = fx.run("""
            export const meta = { name: 'blocked', description: 'owner gate', phases: [] }
            return await agent('secret work', {
              name: 'worker',
              task: 'Do work',
              role: 'worker',
              phase: 'EXECUTE',
            })
        """, extra_cli=["--require-lifecycle"])
        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual((payload or {}).get("error", {}).get("code"), "OWNER_GATE_NOT_PASSED")
        self.assertEqual(fx.calls(), [])

    def test_fit_agent_promotes_lifecycle_node_and_owner_receipt_unlocks_execute(self):
        fx = RunnerFixture()
        receipt = "a" * 64
        state_path = fx.cwd / "lifecycle-state.json"
        state_path.write_text(json.dumps({
            "nodes": {
                "OWNER_GATE": {"status": "PASS", "receipt_sha256": receipt},
                "SCAFFOLD": {"status": "PASS", "receipt_sha256": receipt},
            }
        }))
        completed, payload = fx.run("""
            export const meta = { name: 'host', description: 'fit then execute', phases: ['FIT', 'EXECUTE'] }
            const fit = await agent('fit this task', {
              name: 'fit',
              task: 'Fit check',
              role: 'ARCHITECT',
              phase: 'FIT',
            })
            const work = await agent('do work', {
              name: 'worker',
              task: 'Do work',
              role: 'worker',
              phase: 'EXECUTE',
            })
            return { fit, work }
        """, extra_cli=["--require-lifecycle", "--lifecycle-state", str(state_path)])
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        run_dir = Path(payload["runDir"])
        status = json.loads((run_dir / "live-status.json").read_text())
        self.assertEqual(status["nodes"]["FIT"]["kind"], "lifecycle")
        self.assertEqual(status["nodes"]["FIT"]["status"], "PASS")
        self.assertEqual(status["nodes"]["OWNER_GATE"]["status"], "PASS")
        self.assertEqual(len(fx.calls()), 2)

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
        self.assertEqual(next(value for value in live_status["nodes"].values() if value.get("kind") == "agent")["status"], "failed")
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

    def test_grok_model_uses_grok_child_not_codex(self):
        fx = RunnerFixture()
        completed, payload = fx.run("""
            export const meta = { name: 'grok-child', description: 'grok backend', phases: [] }
            const schema = {
              type: 'object',
              required: ['pass', 'note'],
              properties: { pass: { type: 'boolean' }, note: { type: 'string' } },
            }
            return await agent('evaluate with grok', {
              name: 'g1',
              task: 'Eval',
              role: 'EVALUATOR',
              model: 'grok-4.6',
              effort: 'high',
              schema,
            })
        """)
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        self.assertEqual(payload["result"], {"pass": True, "note": "structured"})
        self.assertEqual(fx.calls(), [])
        grok_calls = fx.grok_calls()
        self.assertEqual(len(grok_calls), 1)
        argv = grok_calls[0]["argv"]
        self.assertNotIn("exec", argv)
        self.assertEqual(argv[argv.index("--output-format") + 1], "json")
        self.assertEqual(argv[argv.index("--model") + 1], "grok-4.6")
        self.assertEqual(argv[argv.index("--reasoning-effort") + 1], "high")
        self.assertIn("--prompt-file", argv)
        self.assertNotIn("--json-schema", argv)
        self.assertIn("--always-approve", argv)
        self.assertEqual(argv[argv.index("--permission-mode") + 1], "bypassPermissions")
        self.assertEqual(argv[argv.index("--max-turns") + 1], "40")
        self.assertIn("--verbatim", argv)

    def test_frontier_ultra_effort_wires_xhigh_on_grok_and_codex(self):
        fx = RunnerFixture()
        schema = "{ type: 'object', required: ['pass', 'note'], properties: { pass: { type: 'boolean' }, note: { type: 'string' } } }"
        completed, payload = fx.run(f"""
            export const meta = {{ name: 'ultra', description: 'wire effort', phases: [] }}
            const schema = {schema}
            return await agent('hard judge', {{
              name: 'x1', task: 'Judge', role: 'EVALUATOR', model: 'grok-4.6', effort: 'ultra', schema,
            }})
        """)
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        argv = fx.grok_calls()[0]["argv"]
        self.assertEqual(argv[argv.index("--reasoning-effort") + 1], "xhigh")

    def test_grok_unwraps_structured_output_envelope(self):
        fx = RunnerFixture()
        envelope = json.dumps({
            "text": "{\"ok\":true}",
            "structuredOutput": {"pass": True, "note": "wrapped"},
        })
        completed, payload = fx.run("""
            export const meta = { name: 'grok-wrap', description: 'unwrap', phases: [] }
            const schema = {
              type: 'object',
              required: ['pass', 'note'],
              properties: { pass: { type: 'boolean' }, note: { type: 'string' } },
            }
            return await agent('unwrap grok envelope', {
              name: 'g2', task: 'Eval', role: 'EVALUATOR', model: 'grok-4.6', schema,
            })
        """, env={"FAKE_GROK_OUTPUT": envelope})
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        self.assertEqual(payload["result"], {"pass": True, "note": "wrapped"})

    def test_grok_extracts_verdict_from_text_when_structured_output_absent(self):
        fx = RunnerFixture()
        envelope = json.dumps({
            "stopReason": "end_turn",
            "num_turns": 15,
            "text": "working...\n{\n  \"pass\": true,\n  \"note\": \"from-text\"\n}\n",
        })
        completed, payload = fx.run("""
            export const meta = { name: 'grok-text', description: 'text extract', phases: [] }
            const schema = {
              type: 'object',
              required: ['pass', 'note'],
              properties: { pass: { type: 'boolean' }, note: { type: 'string' } },
            }
            return await agent('extract from text', {
              name: 'g4', task: 'Eval', role: 'EVALUATOR', model: 'grok-4.6', schema,
            })
        """, env={"FAKE_GROK_OUTPUT": envelope})
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        self.assertEqual(payload["result"], {"pass": True, "note": "from-text"})

    def test_grok_null_structured_output_fails_closed(self):
        fx = RunnerFixture()
        envelope = json.dumps({"structuredOutput": None, "stopReason": "cancelled", "text": "null"})
        completed, payload = fx.run("""
            export const meta = { name: 'grok-null', description: 'null envelope', phases: [] }
            const schema = {
              type: 'object',
              required: ['pass'],
              properties: { pass: { type: 'boolean' } },
            }
            return await agent('null envelope', {
              name: 'g3', task: 'Eval', role: 'EVALUATOR', model: 'grok-4.6', schema,
            })
        """, env={"FAKE_GROK_OUTPUT": envelope})
        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual(payload["error"]["code"], "GROK_OUTPUT_INVALID")

    def test_child_stdout_streams_to_transcript_file_while_running(self):
        import time
        fx = RunnerFixture()
        fx.codex_bin.write_text(textwrap.dedent("""\
            #!/usr/bin/env node
            const fs = require('node:fs')
            const argv = process.argv.slice(2)
            fs.appendFileSync(process.env.FAKE_CODEX_CALLS, JSON.stringify({ argv }) + '\\n')
            process.stdout.write('CHUNK-ONE\\n')
            setTimeout(() => {
              const lastIndex = argv.indexOf('--output-last-message')
              fs.writeFileSync(argv[lastIndex + 1], 'stream done')
              process.stdout.write('CHUNK-TWO\\n')
              process.exit(0)
            }, 3000)
        """))
        fx.codex_bin.chmod(0o755)
        proc = fx.run_async("""
            export const meta = { name: 'stream', description: 'live transcript stream', phases: [] }
            return await agent('stream test', { name: 's1', task: 'Stream', role: 'IMPLEMENTER' })
        """)
        try:
            seen_early = False
            deadline = time.monotonic() + 2.5
            while time.monotonic() < deadline:
                for stdout_file in fx.state_dir.glob("runs/*/transcripts/node-0001/stdout.txt"):
                    if "CHUNK-ONE" in stdout_file.read_text():
                        seen_early = True
                        break
                if seen_early:
                    break
                time.sleep(0.1)
            out, err = proc.communicate(timeout=30)
        finally:
            if proc.poll() is None:
                proc.kill()
        self.assertTrue(seen_early, "child stdout must reach transcripts/<node>/stdout.txt while the child is still running")
        self.assertEqual(proc.returncode, 0, err + out)
        final = next(fx.state_dir.glob("runs/*/transcripts/node-0001/stdout.txt")).read_text()
        self.assertIn("CHUNK-ONE", final)
        self.assertIn("CHUNK-TWO", final)

    def test_claude_child_fenced_json_result_is_extracted(self):
        fx = RunnerFixture()
        fenced = "```json\n{\n  \"pass\": true,\n  \"note\": \"fenced\"\n}\n```"
        envelope = json.dumps({"type": "result", "result": fenced})
        completed, payload = fx.run("""
            export const meta = { name: 'claude-fence', description: 'fenced result envelope', phases: [] }
            const schema = {
              type: 'object',
              required: ['pass', 'note'],
              properties: { pass: { type: 'boolean' }, note: { type: 'string' } },
            }
            return await agent('judge', {
              name: 'c1', task: 'Judge', role: 'EVALUATOR', model: 'opus', schema,
            })
        """, env={"FAKE_CLAUDE_OUTPUT": envelope})
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        self.assertEqual(payload["result"], {"pass": True, "note": "fenced"})

    def test_gemini_child_fenced_multiline_json_text_is_extracted(self):
        fx = RunnerFixture()
        fenced = "Here is the verdict:\n```json\n{\n  \"pass\": true,\n  \"note\": \"plain\"\n}\n```\nDone."
        completed, payload = fx.run("""
            export const meta = { name: 'gemini-fence', description: 'fenced plain stdout', phases: [] }
            const schema = {
              type: 'object',
              required: ['pass', 'note'],
              properties: { pass: { type: 'boolean' }, note: { type: 'string' } },
            }
            return await agent('judge', {
              name: 'g1', task: 'Judge', role: 'EVALUATOR', model: 'gemini-2.5-flash', schema,
            })
        """, env={"FAKE_GEMINI_OUTPUT": fenced})
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        self.assertEqual(payload["result"], {"pass": True, "note": "plain"})

    def test_gemini_child_can_be_served_by_the_agy_shim(self):
        shim = ROOT / "plugins/graph-run/skills/graph-run/scripts/agy_gemini_shim.sh"
        fx = RunnerFixture()
        fake_agy = fx.root / "fake-agy"
        agy_calls = fx.root / "agy-calls.jsonl"
        fake_agy.write_text(textwrap.dedent("""\
            #!/usr/bin/env node
            const fs = require('node:fs')
            fs.appendFileSync(process.env.FAKE_AGY_CALLS, JSON.stringify({ argv: process.argv.slice(2) }) + '\\n')
            process.stdout.write('```json\\n{"pass": true, "note": "via agy"}\\n```\\n')
        """))
        fake_agy.chmod(0o755)
        fx.gemini_bin = shim  # 러너의 gemini 백엔드를 agy 심으로 바꿔 태운다
        completed, payload = fx.run("""
            export const meta = { name: 'agy-shim', description: 'gemini child via agy', phases: [] }
            const schema = {
              type: 'object',
              required: ['pass', 'note'],
              properties: { pass: { type: 'boolean' }, note: { type: 'string' } },
            }
            return await agent('judge', {
              name: 'g1', task: 'Judge', role: 'EVALUATOR', model: 'gemini-2.5-flash', schema,
            })
        """, env={
            "GRAPH_RUN_AGY_BIN": str(fake_agy),
            "FAKE_AGY_CALLS": str(agy_calls),
        })
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        self.assertEqual(payload["result"], {"pass": True, "note": "via agy"})
        argv = json.loads(agy_calls.read_text().splitlines()[-1])["argv"]
        self.assertEqual(argv[argv.index("--model") + 1], "Gemini 3.7 Flash (High)")
        self.assertEqual(argv[argv.index("--mode") + 1], "plan")

    def test_one_graph_mixes_opus_gemini_grok_and_codex_children(self):
        fx = RunnerFixture()
        schema = "{ type: 'object', required: ['pass', 'note'], properties: { pass: { type: 'boolean' }, note: { type: 'string' } } }"
        completed, payload = fx.run(f"""
            export const meta = {{ name: 'mix', description: 'multi vendor', phases: ['Make'] }}
            const schema = {schema}
            const pick = await agent('pick one', {{ name: 'p1', task: 'Pick', role: 'ARCHITECT', phase: 'Make', model: 'opus', schema }})
            const extract = await agent('extract facts', {{ name: 'm1', task: 'Extract', role: 'IMPLEMENTER', phase: 'Make', model: 'gemini-2.5-pro', schema }})
            const judge = await agent('judge', {{ name: 'x1', task: 'Judge', role: 'EVALUATOR', phase: 'Make', model: 'grok-4.6', schema }})
            const make = await agent('make json', {{ name: 'c1', task: 'Make', role: 'IMPLEMENTER', phase: 'Make', model: 'gpt-5.6-luna', schema }})
            return {{ pick, extract, judge, make }}
        """)
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        self.assertEqual(len(fx.claude_calls()), 1)
        self.assertEqual(len(fx.gemini_calls()), 1)
        self.assertEqual(len(fx.grok_calls()), 1)
        self.assertEqual(len(fx.calls()), 1)
        claude_argv = fx.claude_calls()[0]["argv"]
        self.assertEqual(claude_argv[claude_argv.index("--model") + 1], "opus")
        gemini_argv = fx.gemini_calls()[0]["argv"]
        self.assertEqual(gemini_argv[gemini_argv.index("--model") + 1], "gemini-2.5-pro")
        status = json.loads((Path(payload["runDir"]) / "live-status.json").read_text())
        models = {
            node["name"]: node["model_requested"]
            for node in status["nodes"].values()
            if node.get("kind") == "agent"
        }
        self.assertEqual(models["p1"], "opus")
        self.assertEqual(models["m1"], "gemini-2.5-pro")
        self.assertEqual(models["x1"], "grok-4.6")
        self.assertEqual(models["c1"], "gpt-5.6-luna")


if __name__ == "__main__":
    unittest.main()
