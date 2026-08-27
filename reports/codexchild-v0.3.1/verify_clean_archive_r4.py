#!/usr/bin/env python3
"""Verify current v0.3.1 bytes in a clean git archive."""

import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
REPORT = Path(__file__).resolve().parent
EXTRA = Path("tests/test_codexchild_v031_repair.py")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(command, *, cwd=ROOT, timeout=600):
    return subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=timeout)


def manifest(root: Path, relative_paths):
    rows = []
    for relative in sorted(relative_paths):
        path = root / relative
        rows.append({
            "path": relative.as_posix(),
            "sha256": sha256(path),
            "bytes": path.stat().st_size,
        })
    payload = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return rows, hashlib.sha256(payload).hexdigest()


def main():
    tracked_raw = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True
    ).stdout
    tracked = [Path(item.decode()) for item in tracked_raw.split(b"\0") if item]
    relative_paths = set(tracked)
    relative_paths.add(EXTRA)

    modified = set(
        Path(line) for line in run(["git", "diff", "--name-only"]).stdout.splitlines() if line
    )
    overlay_paths = modified | {EXTRA}

    archive_root = Path(tempfile.mkdtemp(prefix="graph-run-v031-r4-archive.", dir="/private/tmp"))
    archive_tar = archive_root / "head.tar"
    subprocess.run(
        ["git", "archive", "--format=tar", f"--output={archive_tar}", "HEAD"],
        cwd=ROOT,
        check=True,
    )
    subprocess.run(["tar", "-xf", archive_tar, "-C", archive_root], check=True)
    archive_tar.unlink()

    for relative in tracked:
        destination = archive_root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / relative, destination)
    destination = archive_root / EXTRA
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / EXTRA, destination)

    source_rows, source_manifest_sha = manifest(ROOT, relative_paths)
    archive_rows, archive_manifest_sha = manifest(archive_root, relative_paths)
    mismatches = [
        source["path"]
        for source, archived in zip(source_rows, archive_rows)
        if source != archived
    ]
    if mismatches or source_manifest_sha != archive_manifest_sha:
        raise SystemExit(f"archive byte mismatch: {mismatches}")

    completed = run(["bash", "tests/run.sh"], cwd=archive_root)
    output = completed.stdout + completed.stderr
    output_path = REPORT / "CLEAN_ARCHIVE_R4_TEST_OUTPUT.txt"
    output_path.write_text(output)
    test_counts = [int(value) for value in re.findall(r"Ran (\d+) tests", output)]
    python_tests = sum(test_counts)
    passed = completed.returncode == 0 and "ALL TESTS PASS" in output and python_tests == 81
    receipt = {
        "schema_version": "codexchild.v031-r4-clean-archive.v1",
        "status": "PASS" if passed else "FAIL",
        "head": run(["git", "rev-parse", "HEAD"]).stdout.strip(),
        "archive_root": str(archive_root),
        "tracked_files": len(tracked),
        "verified_files": len(relative_paths),
        "overlay_files": len(overlay_paths),
        "overlay_paths": sorted(path.as_posix() for path in overlay_paths),
        "source_manifest_sha256": source_manifest_sha,
        "archive_manifest_sha256": archive_manifest_sha,
        "mismatches": mismatches,
        "test_command": "bash tests/run.sh",
        "test_exit_code": completed.returncode,
        "python_tests": python_tests,
        "node_blocks": "PASS" if "blocks ok" in output else "FAIL",
        "marker": "ALL TESTS PASS" if "ALL TESTS PASS" in output else "MISSING",
        "test_output": str(output_path),
        "test_output_sha256": sha256(output_path),
    }
    receipt_path = REPORT / "CLEAN_ARCHIVE_R4_RECEIPT.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "status": receipt["status"],
        "archive_root": str(archive_root),
        "python_tests": python_tests,
        "verified_files": len(relative_paths),
        "overlay_files": len(overlay_paths),
        "manifest_sha256": source_manifest_sha,
        "receipt": str(receipt_path),
        "receipt_sha256": sha256(receipt_path),
    }, sort_keys=True))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
