#!/usr/bin/env python3
"""graph-run 결정적 설치기.

대상 프로젝트에 워크플로우 스크립트 자리와 task 상태 폴더를 깐다.
- 기존 파일은 절대 덮어쓰지 않는다(덮어쓰기 플래그 없음). 멱등.
- 경로는 전부 config로 덮어쓸 수 있다. 기본값만 내장.
"""
import argparse, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATES = HERE.parent / "templates"

DEFAULTS = {
    "workflows_dir": ".claude/workflows",
    "tasks_dir": "tasks",
    "state_dir": "state",
    "artifacts_dir": "artifacts",
    "state_file": "run-state.json",
}
_TASK_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


def _render(template_name: str, task: str) -> str:
    return (TEMPLATES / template_name).read_text(encoding="utf-8").replace("__TASK__", task)


def _check_config_paths(target: Path, cfg: dict) -> None:
    """설정 경로 5종이 target 안에 머무는지 검사. 절대 경로·상위 탈출은 거부."""
    root = target.resolve()
    for key in DEFAULTS:
        value = str(cfg[key])
        if Path(value).is_absolute():
            raise ValueError(f"설정 경로는 절대 경로일 수 없습니다: {key}={value!r}")
        resolved = (target / value).resolve()
        if resolved != root and root not in resolved.parents:
            raise ValueError(f"설정 경로가 대상 폴더를 벗어납니다: {key}={value!r}")


def _warn_unknown_keys(config: dict) -> None:
    for key in config:
        if key not in DEFAULTS:
            print(f"warning: 알 수 없는 설정 키: {key}", file=sys.stderr)


def _place_dir(target: Path, rel: str, acts: list) -> None:
    dst = target / rel
    if dst.is_dir():
        acts.append(("skipped", rel))
        return
    dst.mkdir(parents=True, exist_ok=True)
    acts.append(("created", rel))


def _place(target: Path, rel: str, content: str, acts: list) -> None:
    dst = target / rel
    if dst.exists():
        acts.append(("skipped", rel))
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(content, encoding="utf-8")
    acts.append(("created", rel))


def scaffold(target: Path, task: str, config: dict) -> list:
    if not _TASK_RE.fullmatch(task):
        raise ValueError(f"task 이름이 올바르지 않습니다: {task!r} (영숫자·-·_만)")
    _warn_unknown_keys(config)
    cfg = dict(DEFAULTS, **config)
    target = Path(target)
    _check_config_paths(target, cfg)
    acts: list = []
    task_root = Path(cfg["tasks_dir"]) / task
    _place_dir(target, str(task_root / cfg["artifacts_dir"]), acts)
    _place(target, f"{cfg['workflows_dir']}/{task}.js", _render("workflow.template.js", task), acts)
    _place(target, str(task_root / cfg["state_dir"] / cfg["state_file"]), _render("run-state.json", task), acts)
    return acts


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--target", required=True, help="대상 프로젝트 폴더")
    ap.add_argument("--task", required=True, help="task 이름(워크플로우 이름과 동일)")
    ap.add_argument("--config", help="graph-run.config.json 경로(경로 키 덮어쓰기)")
    a = ap.parse_args(argv)
    try:
        config = json.loads(Path(a.config).read_text(encoding="utf-8")) if a.config else {}
        acts = scaffold(Path(a.target), a.task, config)
    except (ValueError, OSError, json.JSONDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    for action, rel in acts:
        print(f"{action} {rel}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
