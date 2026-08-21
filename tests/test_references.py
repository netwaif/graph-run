import re, unittest
from pathlib import Path
REF = Path(__file__).resolve().parents[1] / "plugins/graph-run/skills/graph-run/references"

class TestRefs(unittest.TestCase):
    def test_files_exist(self):
        for n in ("fit-criteria.md", "principles.md", "tool-rules.md", "state-contract.md"):
            self.assertTrue((REF / n).exists(), n)

    def test_fit_criteria_has_axes_and_four_outcomes(self):
        md = (REF / "fit-criteria.md").read_text()
        self.assertGreaterEqual(len(re.findall(r"^### 축", md, re.M)), 4)
        for o in ("일반 세션", "루프", "서브에이전트", "그래프 진행"):
            self.assertIn(o, md)
        self.assertNotRegex(md, r"점수|임계|threshold|정규식")

    def test_state_contract_min_fields(self):
        md = (REF / "state-contract.md").read_text()
        for k in ("task", "phase", "gates", "artifacts", "runs", "resumeFromRunId"):
            self.assertIn(k, md)

    def test_tool_rules_mentions_hard_constraints(self):
        md = (REF / "tool-rules.md").read_text()
        for k in ("Date.now", "resumeFromRunId", "순수 리터럴", "null"):
            self.assertIn(k, md)

if __name__ == "__main__":
    unittest.main()
