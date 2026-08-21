import subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SK = ROOT / "plugins/graph-run/skills/graph-run"
sys.path.insert(0, str(SK / "scripts"))
from scaffold import scaffold, DEFAULTS  # noqa: E402

class TestTemplate(unittest.TestCase):
    def test_scaffolded_script_passes_dry_check(self):
        tmp = Path(tempfile.mkdtemp())
        scaffold(tmp, "t1", dict(DEFAULTS))
        r = subprocess.run(["bash", str(SK / "scripts/check_script.sh"), str(tmp / ".claude/workflows/t1.js")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_template_carries_all_blocks(self):
        src = (SK / "templates/workflow.template.js").read_text()
        for fn in ("verdictSchema", "routeByFailClass", "withRetry", "dedupBy", "fanoutByData", "reportDropped"):
            self.assertIn(f"function {fn}", src)
        self.assertNotIn("import ", src)

    def test_checklist_has_section_skeleton(self):
        md = (SK / "templates/checklist.md").read_text()
        for h in ("## 산출물", "## 판정 출력", "## fail_class"):
            self.assertIn(h, md)

if __name__ == "__main__":
    unittest.main()
