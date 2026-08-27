#!/usr/bin/env python3
"""Security and no-secret verification for CodexChild v0.3.1 R4."""

import hashlib
import json
import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
REPORT = Path(__file__).resolve().parent
RUNNER = ROOT / "plugins/graph-run/skills/graph-run/scripts/codex_runner.mjs"
SMOKE = REPORT / "smoke-r4"


def sha_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha_file(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def git_bytes(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout


def main():
    diff = git_bytes("diff", "--binary")
    text_diff = git_bytes("diff", "--unified=0", "--no-color").decode("utf-8", errors="replace")
    changed = [line for line in git_bytes("diff", "--name-only").decode().splitlines() if line]
    added = "\n".join(
        line[1:] for line in text_diff.splitlines() if line.startswith("+") and not line.startswith("+++")
    )

    credential_assignment = re.compile(
        r"(?i)(api[_-]?key|access[_-]?token|auth[_-]?token|password|client[_-]?secret)\s*[:=]\s*['\"][^'\"]{8,}['\"]"
    )
    private_key = re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")
    bearer = re.compile(r"(?i)bearer\s+[A-Za-z0-9._~+/=-]{16,}")
    cloud_key = re.compile(r"(?:AKIA|ASIA)[A-Z0-9]{16}")

    added_hits = {
        "credential_assignment": len(credential_assignment.findall(added)),
        "private_key": len(private_key.findall(added)),
        "bearer": len(bearer.findall(added)),
        "cloud_key": len(cloud_key.findall(added)),
    }

    artifact_hits = []
    artifact_files = []
    for path in sorted(SMOKE.rglob("*")):
        if not path.is_file():
            continue
        artifact_files.append(path)
        text = path.read_text(encoding="utf-8", errors="replace")
        if any(pattern.search(text) for pattern in (credential_assignment, private_key, bearer, cloud_key)):
            artifact_hits.append(str(path))

    runner_text = RUNNER.read_text()
    source_checks = {
        "shell_true_hits": len(re.findall(r"shell\s*:\s*true", runner_text)),
        "shell_false_hits": len(re.findall(r"shell\s*:\s*false", runner_text)),
        "raw_unhandled_reason_storage_hits": runner_text.count(".push(reason)"),
        "fixed_callback_error_present": "AGENT_CALLBACK_FAILED" in runner_text,
        "terminal_latch_present": "AGENT_CALLS_CLOSED" in runner_text,
    }
    passed = (
        not any(added_hits.values())
        and not artifact_hits
        and source_checks["shell_true_hits"] == 0
        and source_checks["shell_false_hits"] >= 2
        and source_checks["raw_unhandled_reason_storage_hits"] == 0
        and source_checks["fixed_callback_error_present"]
        and source_checks["terminal_latch_present"]
    )
    receipt = {
        "schema_version": "codexchild.v031-r4-security.v1",
        "status": "PASS" if passed else "FAIL",
        "tracked_diff_sha256": sha_bytes(diff),
        "changed_files": changed,
        "added_line_scan": added_hits,
        "artifact_files_scanned": len(artifact_files),
        "artifact_secret_hits": artifact_hits,
        "source_checks": source_checks,
        "raw_secret_recorded": False,
    }
    path = REPORT / "SECURITY_R4_RECEIPT.json"
    path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "status": receipt["status"],
        "tracked_diff_sha256": receipt["tracked_diff_sha256"],
        "changed_files": len(changed),
        "artifact_files_scanned": len(artifact_files),
        "receipt": str(path),
        "receipt_sha256": sha_file(path),
    }, sort_keys=True))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
