import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "plugins/graph-run/skills/graph-run/scripts/scaffold.py"
sys.path.insert(0, str(SCRIPT.parent))
from scaffold import scaffold, DEFAULTS  # noqa: E402

class TestScaffold(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_fresh_install_creates_layout(self):
        acts = scaffold(self.tmp, "demo", dict(DEFAULTS))
        rel = {r for _, r in acts}
        self.assertIn(".claude/workflows/demo.js", rel)
        self.assertIn("tasks/demo/state/run-state.json", rel)
        self.assertTrue((self.tmp / "tasks/demo/artifacts").is_dir())
        self.assertTrue(all(a == "created" for a, _ in acts))
        st = json.loads((self.tmp / "tasks/demo/state/run-state.json").read_text())
        self.assertEqual(st["task"], "demo")
        for k in ("phase", "gates", "artifacts", "runs"):
            self.assertIn(k, st)
        js = (self.tmp / ".claude/workflows/demo.js").read_text()
        self.assertIn("name: 'demo'", js)

    def test_idempotent_and_never_overwrites(self):
        scaffold(self.tmp, "demo", dict(DEFAULTS))
        target = self.tmp / ".claude/workflows/demo.js"
        target.write_text("USER EDIT")
        acts = scaffold(self.tmp, "demo", dict(DEFAULTS))
        self.assertTrue(all(a == "skipped" for a, _ in acts if _.endswith((".js", ".json"))))
        self.assertEqual(target.read_text(), "USER EDIT")

    def test_config_overrides_paths(self):
        cfg = dict(DEFAULTS, workflows_dir="wf", tasks_dir="jobs")
        acts = scaffold(self.tmp, "x", cfg)
        rel = {r for _, r in acts}
        self.assertIn("wf/x.js", rel)
        self.assertIn("jobs/x/state/run-state.json", rel)

    def test_cli_output_and_exit(self):
        r = subprocess.run([sys.executable, str(SCRIPT), "--target", str(self.tmp), "--task", "cli"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("created .claude/workflows/cli.js", r.stdout)

    def test_cli_config_file(self):
        cfgp = self.tmp / "graph-run.config.json"
        cfgp.write_text(json.dumps({"workflows_dir": "flows"}))
        r = subprocess.run([sys.executable, str(SCRIPT), "--target", str(self.tmp), "--task", "c", "--config", str(cfgp)],
                           capture_output=True, text=True)
        self.assertIn("created flows/c.js", r.stdout)

    def test_rejects_bad_task_name(self):
        with self.assertRaises(ValueError):
            scaffold(self.tmp, "../evil", dict(DEFAULTS))

    def test_rejects_task_name_with_trailing_newline(self):
        with self.assertRaises(ValueError):
            scaffold(self.tmp, "demo\n", dict(DEFAULTS))

    def test_rejects_absolute_config_path(self):
        with self.assertRaises(ValueError):
            scaffold(self.tmp, "demo", dict(DEFAULTS, workflows_dir="/tmp/x"))

    def test_rejects_parent_escape_config_path(self):
        with self.assertRaises(ValueError):
            scaffold(self.tmp, "demo", dict(DEFAULTS, tasks_dir="../../x"))

    def test_records_artifacts_dir(self):
        acts = scaffold(self.tmp, "demo", dict(DEFAULTS))
        rel = {r for _, r in acts}
        self.assertIn("tasks/demo/artifacts", rel)
        acts2 = scaffold(self.tmp, "demo", dict(DEFAULTS))
        self.assertIn(("skipped", "tasks/demo/artifacts"), acts2)

    def test_cli_warns_unknown_config_key(self):
        cfgp = self.tmp / "graph-run.config.json"
        cfgp.write_text(json.dumps({"workflows_dir": "flows", "bogus_key": 1}))
        r = subprocess.run([sys.executable, str(SCRIPT), "--target", str(self.tmp), "--task", "w",
                            "--config", str(cfgp)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("warning: 알 수 없는 설정 키: bogus_key", r.stderr)
        self.assertIn("created flows/w.js", r.stdout)

    def test_cli_bad_config_file(self):
        missing = self.tmp / "does-not-exist.json"
        r = subprocess.run([sys.executable, str(SCRIPT), "--target", str(self.tmp), "--task", "c",
                            "--config", str(missing)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("error:", r.stderr)

        bad = self.tmp / "bad.json"
        bad.write_text("{not valid json")
        r = subprocess.run([sys.executable, str(SCRIPT), "--target", str(self.tmp), "--task", "c",
                            "--config", str(bad)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("error:", r.stderr)

if __name__ == "__main__":
    unittest.main()
