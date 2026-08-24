import json
import os
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "plugins/graph-run/skills/graph-run/scripts/codex_runner.mjs"


class RunnerFixture:
    def __init__(self):
        self.root = Path(tempfile.mkdtemp(prefix="graph-run-codex-test-"))
        self.cwd = self.root / "work tree"
        self.cwd.mkdir()
        self.state_dir = self.cwd / "state"
        self.codex_home = self.root / "canonical codex home"
        self.codex_home.mkdir()
        self.calls_file = self.root / "codex-calls.jsonl"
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
            if (process.env.FAKE_CODEX_MALFORMED === '1') output = '{not-json'
            fs.writeFileSync(argv[lastIndex + 1], output)
        """))
        self.codex_bin.chmod(0o755)

    def calls(self):
        if not self.calls_file.exists():
            return []
        return [json.loads(line) for line in self.calls_file.read_text().splitlines()]

    def run(self, source, *, args=None, args_file=False, resume_from=None, env=None):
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
        child_env = dict(os.environ, FAKE_CODEX_CALLS=str(self.calls_file))
        child_env.update(env or {})
        completed = subprocess.run(command, capture_output=True, text=True, env=child_env)
        lines = [line for line in completed.stdout.splitlines() if line.strip()]
        payload = json.loads(lines[-1]) if lines else None
        return completed, payload


class TestCodexRunner(unittest.TestCase):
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
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "CODEX_CHILD_FAILED")
        self.assertEqual(len(fx.calls()), 1)
        node = json.loads(next((Path(payload["runDir"]) / "nodes").glob("node-*.json")).read_text())
        self.assertEqual(node["status"], "failed")
        cache = [json.loads(line) for line in (Path(payload["runDir"]) / "cache.jsonl").read_text().splitlines()]
        self.assertEqual(cache[0]["status"], "miss_failed")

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
