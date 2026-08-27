import json
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHIM = ROOT / "plugins/graph-run/skills/graph-run/scripts/agy_gemini_shim.sh"


class ShimFixture:
    def __init__(self):
        self.root = Path(tempfile.mkdtemp(prefix="agy-shim-"))
        self.calls = self.root / "agy-calls.jsonl"
        self.fake_agy = self.root / "agy"
        self.fake_agy.write_text(textwrap.dedent("""\
            #!/usr/bin/env node
            const fs = require('node:fs')
            fs.appendFileSync(process.env.FAKE_AGY_CALLS, JSON.stringify({ argv: process.argv.slice(2) }) + '\\n')
            if (Number(process.env.FAKE_AGY_EXIT || 0)) process.exit(Number(process.env.FAKE_AGY_EXIT))
            process.stdout.write(process.env.FAKE_AGY_OUTPUT || '{"pass":true,"notes":"agy ok"}')
            process.stdout.write('\\n')
        """))
        self.fake_agy.chmod(0o755)

    def run(self, *shim_args, env=None):
        import os
        child_env = dict(
            os.environ,
            GRAPH_RUN_AGY_BIN=str(self.fake_agy),
            FAKE_AGY_CALLS=str(self.calls),
        )
        child_env.update(env or {})
        return subprocess.run(["bash", str(SHIM), *shim_args], capture_output=True, text=True, env=child_env)

    def argv(self):
        lines = self.calls.read_text().splitlines()
        return json.loads(lines[-1])["argv"]


class TestAgyGeminiShim(unittest.TestCase):
    def test_translates_gemini_cli_args_to_agy_print_mode(self):
        fx = ShimFixture()
        completed = fx.run("-p", "verify this verdict", "-y", "--model", "gemini-2.5-flash")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        argv = fx.argv()
        self.assertIn("--prompt", argv)
        self.assertEqual(argv[argv.index("--prompt") + 1], "verify this verdict")
        self.assertEqual(argv[argv.index("--model") + 1], "Gemini 3.7 Flash (High)")
        self.assertIn("--mode", argv)
        self.assertEqual(argv[argv.index("--mode") + 1], "plan")
        self.assertIn("--sandbox", argv)
        self.assertIn("agy ok", completed.stdout)

    def test_pro_model_ids_default_to_flash_high_the_measured_stronger_model(self):
        # 중립 벤치 실측(2026-08): 3.7 Flash(high) > 3.1 Pro — pro id도 기본은 Flash(High)
        fx = ShimFixture()
        completed = fx.run("-p", "deep check", "-y", "--model", "gemini-2.5-pro")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        argv = fx.argv()
        self.assertEqual(argv[argv.index("--model") + 1], "Gemini 3.7 Flash (High)")

    def test_pro_model_ids_can_be_pinned_to_gemini_3_1_pro_via_env(self):
        fx = ShimFixture()
        completed = fx.run("-p", "deep check", "-y", "--model", "gemini-2.5-pro",
                           env={"GRAPH_RUN_AGY_PRO_MODEL": "Gemini 3.1 Pro (High)"})
        self.assertEqual(completed.returncode, 0, completed.stderr)
        argv = fx.argv()
        self.assertEqual(argv[argv.index("--model") + 1], "Gemini 3.1 Pro (High)")

    def test_unknown_gemini_model_still_maps_to_default_and_says_so_on_stderr(self):
        fx = ShimFixture()
        completed = fx.run("-p", "x", "-y", "--model", "gemini-9.9-ultra")
        self.assertEqual(completed.returncode, 0, completed.stderr)
        argv = fx.argv()
        self.assertEqual(argv[argv.index("--model") + 1], "Gemini 3.7 Flash (High)")
        self.assertIn("gemini-9.9-ultra", completed.stderr)

    def test_agy_failure_exit_code_passes_through(self):
        fx = ShimFixture()
        completed = fx.run("-p", "x", "-y", env={"FAKE_AGY_EXIT": "41"})
        self.assertEqual(completed.returncode, 41)

    def test_missing_prompt_is_an_error(self):
        fx = ShimFixture()
        completed = fx.run("-y")
        self.assertEqual(completed.returncode, 2)
        self.assertIn("prompt", completed.stderr)


if __name__ == "__main__":
    unittest.main()
