#!/usr/bin/env python3
"""Serve the vendored Dynflow frontend and the graph-run /progress widget.

/progress 데이터 계약 (공개 IA 매핑 — 원본 위젯 소스 아님):
- /api/runs/<id>/dag       : lifecycle 체인 + 에이전트 + (있으면) compile-receipt 기반 도메인 그래프
- /api/runs/<id>/narrator  : events.jsonl + journal.jsonl(log)을 시간순으로 합친 내레이터 피드
- /api/runs/<id>/agent/<node>/live : transcripts/<node>/stdout.txt를 offset부터 — 라이브 전사 tail
"""
from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from dynflow_graph import chat_view, graph_from_run, run_summary
from workflow_progress import PHASE_ORDER, progress_from_run

HERE = Path(__file__).resolve().parent
HTML = HERE / "dynflow-widget" / "index.html"
PROGRESS_HTML = HERE / "progress-widget" / "index.html"


def find_runs(root: Path) -> list[Path]:
    found = []
    if not root.is_dir():
        return found
    for path in root.rglob("live-status.json"):
        found.append(path.parent)
    found.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return found


def _load(path: Path, default):
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def find_receipt(run_dir: Path) -> dict | None:
    """이 런의 task state 폴더(runs/<id>의 두 단계 위)에 있는 영수증만 쓴다.
    전역 탐색은 다른 task의 설계 DAG를 잘못 붙이므로 하지 않는다."""
    run_dir = Path(run_dir)
    if len(run_dir.parents) < 2:
        return None
    direct = run_dir.parents[1] / "compile-receipt.json"
    if direct.is_file():
        return _load(direct, None)
    return None


def dag_from_run(run_dir: Path, root: Path) -> dict:
    live = _load(run_dir / "live-status.json", {})
    nodes_in = live.get("nodes") or {}
    lifecycle = [
        {"id": name, "status": (nodes_in.get(name) or {}).get("status") or "pending"}
        for name in PHASE_ORDER
        if name in nodes_in
    ]
    agents = [
        {
            "id": key,
            "name": node.get("name") or key,
            "phase": node.get("phase") or "FIT",
            "status": node.get("status"),
            "model": node.get("model_requested"),
            "effort": node.get("effort_requested"),
        }
        for key, node in nodes_in.items()
        if node.get("kind") == "agent"
    ]
    domain = {"nodes": [], "edges": []}
    receipt = find_receipt(run_dir)
    if receipt:
        status_by_name = {a["name"]: a["status"] for a in agents}
        edges = []
        rows = []
        has_edges = bool(receipt.get("edges"))
        for row in receipt.get("nodes") or []:
            name = row.get("name")
            kind = row.get("kind") or "agent"
            rows.append({
                "name": name,
                "kind": kind,
                "model": row.get("model"),
                "status": status_by_name.get(name),
            })
            if kind == "agent":
                verifier = f"{name}_verifier"
                rows.append({
                    "name": verifier,
                    "kind": "verifier",
                    "model": row.get("verifier_model"),
                    "status": status_by_name.get(verifier),
                })
                edges.append({"from": name, "to": verifier, "label": "verify"})
                if has_edges:
                    edges.append({"from": verifier, "to": "routeByFailClass", "label": "fail_class"})
        if has_edges:
            rows.append({"name": "routeByFailClass", "kind": "code", "model": None, "status": None})
            for edge in receipt.get("edges") or []:
                route = str(edge.get("route") or "")[:48]
                rows.append({"name": route, "kind": "route", "model": None, "status": None})
                edges.append({"from": "routeByFailClass", "to": route, "label": edge.get("fail_class")})
        domain = {"nodes": rows, "edges": edges, "design_sha256": receipt.get("design_sha256")}
    return {
        "run_id": live.get("run_id") or run_dir.name,
        "status": live.get("status"),
        "lifecycle": lifecycle,
        "agents": agents,
        "domain": domain,
    }


def narrator_from_run(run_dir: Path, after: int = 0) -> dict:
    entries = []
    for line in (run_dir / "events.jsonl").read_text().splitlines() if (run_dir / "events.jsonl").is_file() else []:
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        bits = [str(event.get("event") or "")]
        if event.get("node_id"):
            bits.append(str(event["node_id"]))
        if event.get("status"):
            bits.append(str(event["status"]))
        entries.append({"at": event.get("at") or "", "kind": "event", "text": " ".join(bits)})
    for line in (run_dir / "journal.jsonl").read_text().splitlines() if (run_dir / "journal.jsonl").is_file() else []:
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if record.get("event") != "log":
            continue
        values = record.get("values") or []
        entries.append({
            "at": record.get("at") or "",
            "kind": "log",
            "text": " ".join(str(value) for value in values),
        })
    entries.sort(key=lambda entry: entry["at"])
    return {"entries": entries[after:], "count": len(entries)}


def _digest_line(line: str) -> str | None:
    """자식 CLI의 원시 JSON 줄을 사람이 읽을 텍스트로. 못 읽는 구조 줄은 버린다."""
    stripped = line.strip()
    if not stripped:
        return None
    try:
        record = json.loads(stripped)
    except json.JSONDecodeError:
        return stripped  # 이미 사람 글
    if not isinstance(record, dict):
        return None
    for key in ("result", "text", "message"):
        value = record.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    item = record.get("item")
    if isinstance(item, dict):
        for key in ("text", "content", "command"):
            value = item.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


def live_tail(run_dir: Path, node_id: str, offset: int, stream: str = "stdout", digest: bool = False) -> dict:
    name = "stderr.txt" if stream == "stderr" else "stdout.txt"
    path = run_dir / "transcripts" / node_id / name
    if not path.is_file():
        return {"chunk": "", "size": 0, **({"digest": []} if digest else {})}
    data = path.read_bytes()
    offset = max(0, min(offset, len(data)))
    chunk = data[offset:].decode("utf-8", "replace")
    out = {"chunk": chunk, "size": len(data)}
    if digest:
        out["digest"] = [
            text for text in (_digest_line(line) for line in chunk.splitlines()) if text
        ]
    return out


def create_server(root: Path, port: int) -> ThreadingHTTPServer:
    root = Path(root)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *rest):
            return

        def _json(self, payload, code=200):
            body = json.dumps(payload, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _html(self, file: Path):
            data = file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _find_run(self, run_id: str) -> Path | None:
            return next(
                (r for r in find_runs(root) if run_summary(r)["run_id"] == run_id or r.name == run_id),
                None,
            )

        def do_GET(self):
            parsed = urlparse(self.path)
            path = unquote(parsed.path)
            query = parse_qs(parsed.query)
            if path in {"/", "/index.html"}:
                return self._html(HTML)
            if path in {"/progress", "/progress.html"}:
                return self._html(PROGRESS_HTML)
            if path.startswith("/api/progress/"):
                run = self._find_run(path.split("/")[3])
                if run is None:
                    return self._json({"error": "not found"}, 404)
                return self._json(progress_from_run(run))
            if path == "/api/health":
                return self._json({"ok": True})
            if path == "/api/runs":
                return self._json([run_summary(run) for run in find_runs(root)])
            if path.startswith("/api/runs/") and path.endswith("/result"):
                run = self._find_run(path.split("/")[3])
                if run is None:
                    return self._json({"error": "not found"}, 404)
                result = (run / "result.json").read_text() if (run / "result.json").is_file() else ""
                return self._json({"result": result})
            if path.startswith("/api/runs/") and path.endswith("/dag"):
                run = self._find_run(path.split("/")[3])
                if run is None:
                    return self._json({"error": "not found"}, 404)
                return self._json(dag_from_run(run, root))
            if path.startswith("/api/runs/") and path.endswith("/narrator"):
                run = self._find_run(path.split("/")[3])
                if run is None:
                    return self._json({"error": "not found"}, 404)
                after = int(query.get("after", ["0"])[0] or 0)
                return self._json(narrator_from_run(run, after))
            if path.startswith("/api/runs/") and "/agent/" in path and path.endswith("/live"):
                parts = path.split("/")
                run = self._find_run(parts[3])
                if run is None:
                    return self._json({"error": "not found"}, 404)
                offset = int(query.get("offset", ["0"])[0] or 0)
                stream = query.get("stream", ["stdout"])[0]
                digest = query.get("digest", ["0"])[0] in {"1", "true"}
                return self._json(live_tail(run, parts[5], offset, stream, digest))
            if path.startswith("/api/runs/") and "/agent/" in path:
                parts = path.split("/")
                run = self._find_run(parts[3])
                if run is None:
                    return self._json({"error": "not found"}, 404)
                agent_id = parts[5]
                last = run / "transcripts" / agent_id / "last-message.txt"
                prompt = run / "transcripts" / agent_id / "prompt.txt"
                return self._json({
                    "prompt": prompt.read_text()[:8000] if prompt.is_file() else "",
                    "result": last.read_text()[:8000] if last.is_file() else "",
                    "steps": [],
                })
            if path.startswith("/api/runs/"):
                run = self._find_run(path.split("/")[3])
                if run is None:
                    return self._json({"error": "not found"}, 404)
                return self._json(graph_from_run(run))
            if path == "/api/chat":
                runs = find_runs(root)
                return self._json({"text": chat_view(runs[0]) if runs else ""})
            self.send_response(404)
            self.end_headers()

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, help="directory that contains runs/*/live-status.json")
    parser.add_argument("--port", type=int, default=8788)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    server = create_server(Path(args.root), args.port)
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(url, flush=True)
    if args.open:
        import subprocess
        subprocess.Popen(["open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    server.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
