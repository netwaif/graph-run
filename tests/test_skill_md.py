import re, unittest
from pathlib import Path
SK = Path(__file__).resolve().parents[1] / "plugins/graph-run/skills/graph-run"

class TestSkill(unittest.TestCase):
    def test_frontmatter(self):
        md = (SK / "SKILL.md").read_text()
        self.assertTrue(md.startswith("---\nname: graph-run\n"))
        self.assertRegex(md, re.compile(r"^description: .+graph-run.+", re.M))

    def test_steps_and_references_linked(self):
        md = (SK / "SKILL.md").read_text()
        for s in ("0. 적합성 판정", "1. 설계 제시", "2. 승인 게이트", "3. 설치·작성", "4. 실행", "5. 보고"):
            self.assertIn(s, md)
        for r in ("references/fit-criteria.md", "references/principles.md", "references/tool-rules.md",
                  "references/state-contract.md", "scripts/scaffold.py", "scripts/check_script.sh", "templates/checklist.md"):
            self.assertIn(r, md)
        self.assertIn("examples/*/README.md", md)

    def test_examples_readme(self):
        md = (SK.parents[1] / "examples/README.md").read_text()
        self.assertIn("README.md", md)

    def test_explicit_host_runtime_selection(self):
        md = (SK / "SKILL.md").read_text()
        for text in (
            "Claude Code", "Codex", "Workflow({", "codex_runner.mjs",
            "codex_model_plan.py", "--model-plan", "events.jsonl", "live-status.json",
            "/graph-run:graph-run", "$graph-run", "--resume-from",
            "host-lifecycle.js", "Grok",
        ):
            self.assertIn(text, md)

    def test_owner_gate_is_a_machine_condition_and_tables_come_from_result_json(self):
        md = (SK / "SKILL.md").read_text()
        for text in (
            "compile_workflow.py", "approval.json", "design_sha256",
            "result.fit.axes", "result.design.nodes", "OWNER_GATE",
            "WORKFLOW_BODY_MODIFIED",
        ):
            self.assertIn(text, md)
        self.assertNotIn("SCAFFOLD는 그 표로", md)


if __name__ == "__main__":
    unittest.main()
