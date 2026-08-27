import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_codex_runner import RunnerFixture

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugins/graph-run/skills/graph-run/scripts"
COMPILE = SCRIPTS / "compile_workflow.py"
SCAFFOLD = SCRIPTS / "scaffold.py"
CHECK = SCRIPTS / "check_script.sh"
TEMPLATE = ROOT / "plugins/graph-run/skills/graph-run/templates/workflow.template.js"

DESIGN = {
    "nodes": [
        {
            "name": "extract",
            "input": "one source only",
            "schema": "places",
            "model": "opus",
            "isolation": "no other sources",
            "count_source": "item count",
        },
        {
            "name": "judge",
            "input": "one ambiguous place",
            "schema": "verdict",
            "model": "sonnet",
            "isolation": "one item",
            "count_source": "fixed",
        },
    ],
    "edges": [{"fail_class": "missing", "route": "retry lookup"}],
}


def canonical_sha(design: dict) -> str:
    blob = json.dumps(design, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


class CompileFixture:
    def __init__(self, design=None, task="demo"):
        self.root = Path(tempfile.mkdtemp(prefix="compile-workflow-"))
        self.task = task
        self.design = json.loads(json.dumps(design if design is not None else DESIGN))
        self.design_path = self.root / "design.json"
        self.design_path.write_text(json.dumps(self.design, ensure_ascii=False))
        self.approval_path = self.root / "approval.json"
        self.write_approval()

    def write_approval(self, **overrides):
        payload = {
            "task": self.task,
            "design_sha256": canonical_sha(self.design),
            "owner_approved": True,
            "approved_by": "owner",
            "approved_at": "2026-08-26T20:00:00+09:00",
        }
        payload.update(overrides)
        self.approval_path.write_text(json.dumps(payload, ensure_ascii=False))
        return payload

    @property
    def out(self) -> Path:
        return self.root / ".claude" / "workflows" / f"{self.task}.js"

    @property
    def lifecycle(self) -> Path:
        return self.root / "tasks" / self.task / "state" / "lifecycle-state.json"

    def compile(self, *extra, design=None, approval=None):
        return subprocess.run(
            [
                "python3", str(COMPILE),
                "--design", str(design or self.design_path),
                "--approval", str(approval or self.approval_path),
                "--task", self.task,
                "--target", str(self.root),
                *extra,
            ],
            capture_output=True, text=True,
        )

    def scaffold(self):
        return subprocess.run(
            ["python3", str(SCAFFOLD), "--target", str(self.root), "--task", self.task],
            capture_output=True, text=True,
        )


class TestCompileGates(unittest.TestCase):
    def test_refuses_without_owner_approval(self):
        fx = CompileFixture()
        fx.write_approval(owner_approved=False)
        completed = fx.compile()
        self.assertEqual(completed.returncode, 2, completed.stdout)
        self.assertIn("OWNER_NOT_APPROVED", completed.stderr)
        self.assertFalse(fx.out.exists())

    def test_refuses_when_approved_table_sha_does_not_match_design_bytes(self):
        fx = CompileFixture()
        fx.design["nodes"][0]["model"] = "haiku"
        fx.design_path.write_text(json.dumps(fx.design, ensure_ascii=False))
        completed = fx.compile()
        self.assertEqual(completed.returncode, 2, completed.stdout)
        self.assertIn("DESIGN_SHA_MISMATCH", completed.stderr)
        self.assertFalse(fx.out.exists())

    def test_refuses_when_approval_is_for_another_task(self):
        fx = CompileFixture()
        fx.write_approval(task="other")
        completed = fx.compile()
        self.assertEqual(completed.returncode, 2, completed.stdout)
        self.assertIn("APPROVAL_TASK_MISMATCH", completed.stderr)

    def test_refuses_blank_fail_class_edge(self):
        design = json.loads(json.dumps(DESIGN))
        design["edges"] = [{"fail_class": "   ", "route": "somewhere"}]
        fx = CompileFixture(design=design)
        completed = fx.compile()
        self.assertEqual(completed.returncode, 2, completed.stdout)
        self.assertIn("EDGE_FAIL_CLASS_INVALID", completed.stderr)


class TestCompileWrites(unittest.TestCase):
    def test_writes_checkable_workflow_from_design(self):
        fx = CompileFixture()
        completed = fx.compile()
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        self.assertIn(f"created .claude/workflows/{fx.task}.js", completed.stdout)
        text = fx.out.read_text()
        self.assertNotIn("Date.now", text)
        self.assertNotIn("import ", text)
        self.assertNotIn("require(", text)
        self.assertIn("extract", text)
        self.assertIn("one source only", text)
        self.assertIn("routeByFailClass", text)
        check = subprocess.run(["bash", str(CHECK), str(fx.out)], capture_output=True, text=True)
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

    def test_accepts_a_host_result_json_and_extracts_design(self):
        fx = CompileFixture()
        result_path = fx.root / "result.json"
        result_path.write_text(json.dumps({
            "ok": True,
            "result": {"waiting": "OWNER_GATE", "design": fx.design},
        }, ensure_ascii=False))
        completed = fx.compile(design=result_path)
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        self.assertTrue(fx.out.is_file())

    def test_fills_the_empty_scaffold_body_instead_of_skipping(self):
        fx = CompileFixture()
        scaffolded = fx.scaffold()
        self.assertEqual(scaffolded.returncode, 0, scaffolded.stderr)
        self.assertTrue(fx.out.is_file())
        self.assertIn("본문을 설계대로 채우세요", fx.out.read_text())
        completed = fx.compile()
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        self.assertIn(f"filled .claude/workflows/{fx.task}.js", completed.stdout)
        text = fx.out.read_text()
        self.assertNotIn("본문을 설계대로 채우세요", text)
        self.assertIn("one source only", text)

    def test_never_overwrites_a_hand_edited_workflow(self):
        fx = CompileFixture()
        fx.scaffold()
        edited = fx.out.read_text() + "\n// human edit\n"
        fx.out.write_text(edited)
        completed = fx.compile()
        self.assertEqual(completed.returncode, 2, completed.stdout)
        self.assertIn("WORKFLOW_BODY_MODIFIED", completed.stderr)
        self.assertEqual(fx.out.read_text(), edited)

    def test_recompiling_its_own_output_is_refused(self):
        fx = CompileFixture()
        self.assertEqual(fx.compile().returncode, 0)
        original = fx.out.read_bytes()
        second = fx.compile()
        self.assertEqual(second.returncode, 2, second.stdout)
        self.assertIn("WORKFLOW_BODY_MODIFIED", second.stderr)
        self.assertEqual(fx.out.read_bytes(), original)

    def test_verifier_is_a_different_eye_than_the_producer(self):
        fx = CompileFixture()
        self.assertEqual(fx.compile().returncode, 0)
        text = fx.out.read_text()
        self.assertIn("extract_verifier", text)
        self.assertNotRegex(text, r"name: 'extract_verifier'[\s\S]{0,240}model: 'opus'")
        self.assertNotRegex(text, r"name: 'judge_verifier'[\s\S]{0,240}model: 'sonnet'")
        receipt = json.loads((fx.root / "tasks" / fx.task / "state" / "compile-receipt.json").read_text())
        self.assertEqual(receipt["design_sha256"], canonical_sha(fx.design))
        by_name = {row["name"]: row for row in receipt["nodes"]}
        self.assertEqual(by_name["extract"]["model"], "opus")
        self.assertNotEqual(by_name["extract"]["verifier_model"], "opus")
        self.assertNotEqual(by_name["judge"]["verifier_model"], "sonnet")

    def test_writes_owner_gate_receipt_for_run_two(self):
        fx = CompileFixture()
        self.assertEqual(fx.compile().returncode, 0)
        state = json.loads(fx.lifecycle.read_text())
        owner = state["nodes"]["OWNER_GATE"]
        self.assertEqual(owner["status"], "PASS")
        self.assertEqual(
            owner["receipt_sha256"],
            hashlib.sha256(fx.approval_path.read_bytes()).hexdigest(),
        )

    def test_maker_schema_lists_declared_fail_classes(self):
        design = json.loads(json.dumps(DESIGN))
        design["edges"].append({"fail_class": "format_invalid", "route": "repair format"})
        fx = CompileFixture(design=design)
        self.assertEqual(fx.compile().returncode, 0)
        text = fx.out.read_text()
        self.assertRegex(text, r"fail_class[\s\S]{0,300}missing")
        self.assertRegex(text, r"fail_class[\s\S]{0,300}format_invalid")

    def test_fanout_predicate_is_explicit_opt_in_not_index_based(self):
        fx = CompileFixture()
        self.assertEqual(fx.compile().returncode, 0)
        text = fx.out.read_text()
        self.assertIn("needsJudgment === true", text)
        self.assertNotIn("needsJudgment !== false", text)
        self.assertNotRegex(text, r"nodes\[\s*i\s*\]")


class TestCodeNodes(unittest.TestCase):
    """model이 'none'으로 시작하는 행은 결정적 코드 칸 — 에이전트를 만들지 않는다."""

    def _design_with_code_node(self):
        design = json.loads(json.dumps(DESIGN))
        design["nodes"].append({
            "name": "merge_join",
            "input": "the pass queue and late-arriving fixed entries",
            "schema": "mergedPlaces",
            "model": "none — deterministic code node",
            "isolation": "code only",
            "count_source": "fixed",
        })
        return design

    def test_code_node_row_compiles_to_stub_not_agents(self):
        fx = CompileFixture(design=self._design_with_code_node())
        completed = fx.compile()
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        text = fx.out.read_text()
        self.assertNotRegex(text, r"name: ['\"]merge_join_verifier['\"]")
        self.assertNotRegex(text, r"agent\([\s\S]{0,120}name: ['\"]merge_join['\"]")
        self.assertIn("merge_join", text)
        receipt = json.loads((fx.root / "tasks" / fx.task / "state" / "compile-receipt.json").read_text())
        by_name = {row["name"]: row for row in receipt["nodes"]}
        self.assertEqual(by_name["merge_join"]["kind"], "code")
        self.assertNotIn("verifier_model", by_name["merge_join"])
        self.assertEqual(by_name["extract"].get("kind", "agent"), "agent")

    def test_code_node_runs_without_llm_calls(self):
        fx = CompileFixture(design=self._design_with_code_node())
        self.assertEqual(fx.compile().returncode, 0)
        runner = RunnerFixture()
        state_path = runner.cwd / "lifecycle-state.json"
        state_path.write_text(fx.lifecycle.read_text())
        outputs = [
            {"pass": True, "fail_class": "", "notes": "fine"},
            {"pass": True, "notes": "verified"},
        ]
        completed, payload = runner.run(
            fx.out.read_text(),
            args={"items": []},
            extra_cli=["--require-lifecycle", "--lifecycle-state", str(state_path)],
            env={"FAKE_CODEX_OUTPUTS": json.dumps(outputs)},
        )
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        self.assertEqual(len(runner.calls()), 2)  # judge maker+verifier만 — 코드 칸은 LLM 0회
        self.assertEqual(payload["result"]["ok"], True)


class TestCompiledScriptRuns(unittest.TestCase):
    """The compiled file is run by the same runner as run 2."""

    def _compiled(self):
        fx = CompileFixture()
        completed = fx.compile()
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        return fx

    def test_run_two_is_blocked_until_owner_gate_passes(self):
        fx = self._compiled()
        runner = RunnerFixture()
        completed, payload = runner.run(
            fx.out.read_text(),
            args={"items": []},
            extra_cli=["--require-lifecycle"],
            env={"FAKE_CODEX_OUTPUTS": json.dumps([])},
        )
        self.assertNotEqual(completed.returncode, 0)
        self.assertEqual(payload["error"]["code"], "OWNER_GATE_NOT_PASSED")

    def test_only_items_marked_for_judgment_spawn_agents(self):
        fx = self._compiled()
        runner = RunnerFixture()
        state_path = runner.cwd / "lifecycle-state.json"
        state_path.write_text(fx.lifecycle.read_text())
        outputs = [
            {"pass": False, "fail_class": "missing", "notes": "no source"},
            {"pass": True, "notes": "verified"},
            {"pass": True, "fail_class": "", "notes": "fine"},
            {"pass": True, "notes": "verified"},
        ]
        completed, payload = runner.run(
            fx.out.read_text(),
            args={"items": [
                {"needsJudgment": True, "input": "ambiguous one"},
                {"needsJudgment": False, "input": "clear one"},
                {"input": "unmarked one"},
            ]},
            extra_cli=["--require-lifecycle", "--lifecycle-state", str(state_path)],
            env={"FAKE_CODEX_OUTPUTS": json.dumps(outputs)},
        )
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        self.assertEqual(len(runner.calls()), 4)
        self.assertEqual(payload["result"]["ok"], True)
        self.assertEqual(len(payload["result"]["auto"]), 2)

    def test_unknown_fail_class_is_not_success(self):
        fx = self._compiled()
        runner = RunnerFixture()
        state_path = runner.cwd / "lifecycle-state.json"
        state_path.write_text(fx.lifecycle.read_text())
        outputs = [
            {"pass": False, "fail_class": "never_seen", "notes": "surprise"},
            {"pass": True, "notes": "verified"},
            {"pass": True, "fail_class": "", "notes": "fine"},
            {"pass": True, "notes": "verified"},
        ]
        completed, payload = runner.run(
            fx.out.read_text(),
            args={"items": [{"needsJudgment": True, "input": "ambiguous one"}]},
            extra_cli=["--require-lifecycle", "--lifecycle-state", str(state_path)],
            env={"FAKE_CODEX_OUTPUTS": json.dumps(outputs)},
        )
        self.assertEqual(completed.returncode, 0, completed.stderr + completed.stdout)
        self.assertEqual(payload["result"]["ok"], False)
        self.assertEqual(payload["result"]["fail_closed"], "UNHANDLED_FAIL_CLASS")
        self.assertIn("never_seen", payload["result"]["unhandled"])


if __name__ == "__main__":
    unittest.main()
