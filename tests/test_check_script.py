import subprocess, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
CHK = ROOT / "plugins/graph-run/skills/graph-run/scripts/check_script.sh"

def run(src: str):
    p = Path(tempfile.mkdtemp()) / "wf.js"; p.write_text(src)
    return subprocess.run(["bash", str(CHK), str(p)], capture_output=True, text=True)

class TestCheck(unittest.TestCase):
    def test_ok(self):
        r = run("export const meta = { name: 'a', description: 'b', phases: [] }\nconst x = 1\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
    def test_syntax_error(self):
        self.assertNotEqual(run("export const meta = { name: 'a' \n").returncode, 0)
    def test_missing_meta(self):
        self.assertNotEqual(run("const y = 2\n").returncode, 0)
    def test_meta_not_literal(self):
        r = run("export const meta = { name: `a${1}`, description: f(), phases: [] }\n")
        self.assertNotEqual(r.returncode, 0)

if __name__ == "__main__":
    unittest.main()
