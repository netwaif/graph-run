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
    def test_workflow_dialect_ok(self):
        r = run(
            "export const meta = { name: 'a', description: 'b', phases: [] }\n"
            "const r = await Promise.resolve(1)\n"
            "return { r }\n"
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
    def test_single_line_meta_with_semicolon_ok(self):
        r = run(
            "export const meta = { name: 'a', description: 'b', phases: [] };\n"
            "const r = await Promise.resolve(1)\n"
            "return { r }\n"
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_rejects_date_now(self):
        r = run(
            "export const meta = { name: 'a', description: 'b', phases: [] }\n"
            "const t = Date.now()\n"
        )
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("FAIL: 실행 시 깨지는 호출", r.stdout)

    def test_rejects_math_random(self):
        r = run(
            "export const meta = { name: 'a', description: 'b', phases: [] }\n"
            "const t = Math.random()\n"
        )
        self.assertNotEqual(r.returncode, 0)

    def test_rejects_new_date_no_arg(self):
        r = run(
            "export const meta = { name: 'a', description: 'b', phases: [] }\n"
            "const t = new Date()\n"
        )
        self.assertNotEqual(r.returncode, 0)

    def test_rejects_require(self):
        r = run(
            "export const meta = { name: 'a', description: 'b', phases: [] }\n"
            "const fs = require('node:fs')\n"
        )
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("FAIL: 실행 시 깨지는 호출", r.stdout)

    def test_rejects_dynamic_import(self):
        r = run(
            "export const meta = { name: 'a', description: 'b', phases: [] }\n"
            "const fs = await import('node:fs')\n"
        )
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("FAIL: 실행 시 깨지는 호출", r.stdout)

    def test_allows_forbidden_words_in_strings_and_comments(self):
        r = run(
            "export const meta = { name: 'a', description: 'b', phases: [] }\n"
            "const s = 'Date.now() 는 금지'\n"
            "// Date.now() 금지 / require() 금지\n"
            "const u = `Math.random() 금지`\n"
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_meta_description_with_parens_ok(self):
        r = run("export const meta = { name: 'a', description: 'run step(1)', phases: [] }\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_meta_missing_name_fails(self):
        r = run("export const meta = {}\n")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("FAIL: meta에 name/description 필요", r.stdout)

    def test_meta_template_interpolation_still_rejected(self):
        r = run("export const meta = { name: `a${1}`, description: 'b', phases: [] }\n")
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
