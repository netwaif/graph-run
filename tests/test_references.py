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
        self.assertNotRegex(md, r"둘 이상|세 개 이상|\d+개 이상")

    def test_principles_forbids_hard_rules(self):
        md = (REF / "principles.md").read_text()
        section = md.split("## 금지", 1)[1]
        for k in ("무조건 재시도", "모델", "배리어"):
            self.assertIn(k, section)

    def test_state_contract_min_fields(self):
        md = (REF / "state-contract.md").read_text()
        for k in ("task", "phase", "gates", "artifacts", "runs", "resumeFromRunId"):
            self.assertIn(k, md)

    def test_tool_rules_mentions_hard_constraints(self):
        md = (REF / "tool-rules.md").read_text()
        for k in ("Date.now", "resumeFromRunId", "순수 리터럴", "null"):
            self.assertIn(k, md)

    def test_host_specific_runtime_contracts_are_documented(self):
        tool_rules = (REF / "tool-rules.md").read_text()
        state_contract = (REF / "state-contract.md").read_text()
        for text in (
            "Claude Code", "Codex", "codex_runner.mjs", "codex_model_plan.py",
            "--model-plan", "model_requested", "requested_not_verified",
            "recommendation_sha256", "AGENT_RESULT_UNCONSUMED",
            "AGENT_CALLBACK_FAILED", "AGENT_CALLS_CLOSED", "same-UID",
            "Grok", "Gemini", "Claude", "lifecycle_seed", "OWNER_GATE_NOT_PASSED", "--require-lifecycle",
        ):
            self.assertIn(text, tool_rules)
        for text in (
            "Claude Code", "Codex", "codex_runner.mjs", "model-plan.json",
            "modelPlanHash", "events.jsonl", "live-status.json",
            "recommendation_sha256", "AGENT_RESULT_UNCONSUMED",
            "AGENT_CALLBACK_FAILED", "AGENT_CALLS_CLOSED", "same-UID",
        ):
            self.assertIn(text, state_contract)
        for text in ("journal.jsonl", "result.json", "cache.jsonl", "transcripts"):
            self.assertIn(text, state_contract)

if __name__ == "__main__":
    unittest.main()
