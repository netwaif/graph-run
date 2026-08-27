import json
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "plugins/graph-run/skills/graph-run/scripts"
sys.path.insert(0, str(SCRIPTS))

from live_widget_server import create_server  # noqa: E402
from workflow_progress import progress_from_run  # noqa: E402

LIVE_STATUS = {
    "run_id": "gr_test_run",
    "status": "running",
    "started_at": "2026-08-27T00:00:00+09:00",
    "nodes": {
        "FIT": {"kind": "lifecycle", "name": "FIT", "status": "PASS"},
        "DESIGN": {"kind": "lifecycle", "name": "DESIGN", "status": "PASS"},
        "OWNER_GATE": {"kind": "lifecycle", "name": "OWNER_GATE", "status": "PASS"},
        "SCAFFOLD": {"kind": "lifecycle", "name": "SCAFFOLD", "status": "pending"},
        "node-0001": {
            "kind": "agent", "name": "extract", "task": "extract", "role": "IMPLEMENTER",
            "phase": "Make", "status": "running", "model_requested": "sonnet",
            "effort_requested": "medium", "elapsed_ms": 1200,
        },
        "node-0002": {
            "kind": "agent", "name": "extract_verifier", "task": "extract verify", "role": "EVALUATOR",
            "phase": "Make", "status": "queued", "model_requested": "grok-4.6",
            "effort_requested": "high", "elapsed_ms": 0,
        },
    },
}

RECEIPT = {
    "task": "smoke",
    "design_sha256": "f" * 64,
    "nodes": [
        {"name": "extract", "kind": "agent", "model": "sonnet", "count_source": "item count",
         "verifier_model": "grok-4.6", "verifier_effort": "high"},
        {"name": "merge_join", "kind": "code", "model": "none — deterministic code node", "count_source": "fixed"},
    ],
    "edges": [{"fail_class": "missing", "route": "retry lookup"}],
}


class ServerFixture:
    def __init__(self):
        self.root = Path(tempfile.mkdtemp(prefix="widget-server-"))
        run = self.root / "runs" / "gr_test_run"
        (run / "transcripts" / "node-0001").mkdir(parents=True)
        (run / "live-status.json").write_text(json.dumps(LIVE_STATUS, ensure_ascii=False))
        (run / "events.jsonl").write_text(
            json.dumps({"at": "2026-08-27T00:00:01+09:00", "event": "run_start"}) + "\n"
            + json.dumps({"at": "2026-08-27T00:00:02+09:00", "event": "node_status",
                          "node_id": "node-0001", "status": "running"}) + "\n"
        )
        (run / "journal.jsonl").write_text(
            json.dumps({"sequence": 1, "at": "2026-08-27T00:00:03+09:00", "event": "log",
                        "values": ["dedup: 5→4 (1 누락)"]}, ensure_ascii=False) + "\n"
        )
        (run / "transcripts" / "node-0001" / "stdout.txt").write_text("first chunk\n")
        (self.root / "compile-receipt.json").write_text(json.dumps(RECEIPT, ensure_ascii=False))
        self.run_dir = run
        self.server = create_server(self.root, 0)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def get(self, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}") as response:
            return response.status, response.read().decode()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class TestWidgetServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fx = ServerFixture()

    @classmethod
    def tearDownClass(cls):
        cls.fx.close()

    def test_dag_endpoint_has_lifecycle_chain_and_domain_edges(self):
        status, body = self.fx.get("/api/runs/gr_test_run/dag")
        self.assertEqual(status, 200)
        dag = json.loads(body)
        lifecycle_ids = [n["id"] for n in dag["lifecycle"]]
        self.assertEqual(lifecycle_ids, ["FIT", "DESIGN", "OWNER_GATE", "SCAFFOLD"])
        agent_names = {a["name"] for a in dag["agents"]}
        self.assertIn("extract", agent_names)
        domain = dag["domain"]
        kinds = {n["name"]: n["kind"] for n in domain["nodes"]}
        self.assertEqual(kinds["extract"], "agent")
        self.assertEqual(kinds["merge_join"], "code")
        edges = domain["edges"]
        self.assertIn({"from": "extract", "to": "extract_verifier", "label": "verify"}, edges)
        self.assertTrue(any(e["label"] == "missing" for e in edges))

    def test_dag_domain_is_empty_for_a_run_without_its_own_receipt(self):
        # 다른 task의 compile-receipt가 이 런의 DAG에 잘못 붙으면 안 된다
        other = self.fx.root / "elsewhere" / "state" / "runs" / "gr_other_run"
        other.mkdir(parents=True, exist_ok=True)
        live = json.loads(json.dumps(LIVE_STATUS))
        live["run_id"] = "gr_other_run"
        (other / "live-status.json").write_text(json.dumps(live, ensure_ascii=False))
        status, body = self.fx.get("/api/runs/gr_other_run/dag")
        self.assertEqual(status, 200)
        dag = json.loads(body)
        self.assertEqual(dag["domain"]["nodes"], [])

    def test_narrator_merges_events_and_log_lines(self):
        status, body = self.fx.get("/api/runs/gr_test_run/narrator")
        self.assertEqual(status, 200)
        feed = json.loads(body)
        texts = " | ".join(entry["text"] for entry in feed["entries"])
        self.assertIn("run_start", texts)
        self.assertIn("dedup: 5→4", texts)
        after = feed["count"]
        status, body = self.fx.get(f"/api/runs/gr_test_run/narrator?after={after}")
        self.assertEqual(json.loads(body)["entries"], [])

    def test_agent_live_tail_returns_new_bytes_only(self):
        status, body = self.fx.get("/api/runs/gr_test_run/agent/node-0001/live")
        self.assertEqual(status, 200)
        first = json.loads(body)
        self.assertIn("first chunk", first["chunk"])
        size = first["size"]
        status, body = self.fx.get(f"/api/runs/gr_test_run/agent/node-0001/live?offset={size}")
        self.assertEqual(json.loads(body)["chunk"], "")
        with open(self.fx.run_dir / "transcripts" / "node-0001" / "stdout.txt", "a") as fh:
            fh.write("second chunk\n")
        status, body = self.fx.get(f"/api/runs/gr_test_run/agent/node-0001/live?offset={size}")
        tail = json.loads(body)
        self.assertEqual(tail["chunk"], "second chunk\n")

    def test_live_digest_turns_child_json_into_readable_lines(self):
        node_dir = self.fx.run_dir / "transcripts" / "node-0009"
        node_dir.mkdir(parents=True, exist_ok=True)
        (node_dir / "stdout.txt").write_text(
            json.dumps({"type": "result", "result": "추출 판정: △△식당은 주소 두 개 병기로 모호"}, ensure_ascii=False) + "\n"
            + json.dumps({"type": "item.completed", "item": {"type": "reasoning", "text": "소스를 대조하는 중"}}, ensure_ascii=False) + "\n"
            + "plain progress line\n"
        )
        status, body = self.fx.get("/api/runs/gr_test_run/agent/node-0009/live?digest=1")
        self.assertEqual(status, 200)
        digest = json.loads(body)["digest"]
        joined = " | ".join(digest)
        self.assertIn("추출 판정", joined)
        self.assertIn("소스를 대조하는 중", joined)
        self.assertIn("plain progress line", joined)
        self.assertNotIn('"type"', joined)

    def test_progress_page_mentions_dag_and_disclaimer(self):
        status, body = self.fx.get("/progress")
        self.assertEqual(status, 200)
        self.assertIn("원본 위젯 아님", body)
        for token in ("/dag", "/narrator", "/live"):
            self.assertIn(token, body)


class TestProgressPhases(unittest.TestCase):
    def test_domain_phase_agents_are_visible(self):
        root = Path(tempfile.mkdtemp(prefix="progress-phase-"))
        run = root / "runs" / "gr_test_run"
        run.mkdir(parents=True)
        (run / "live-status.json").write_text(json.dumps(LIVE_STATUS, ensure_ascii=False))
        view = progress_from_run(run)
        by_name = {p["name"]: p for p in view["phases"]}
        self.assertIn("Make", by_name)
        self.assertEqual(by_name["Make"]["agent_count"], 2)


if __name__ == "__main__":
    unittest.main()
