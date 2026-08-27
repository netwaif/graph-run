#!/usr/bin/env python3
"""Compile cross-vendor router recommendations into a CodexChild model plan."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from vendor_tier import assign


ROUTING_SPEC_SCHEMA = "codexchild.routing-spec.v1"
MODEL_PLAN_SCHEMA = "codexchild.model-plan.v1"
COMPILER_NAME = "graph-run-codex-model-plan"
COMPILER_VERSION = "0.3.1"
ROUTER_NAME = "cross-vendor-model-effort-router"
LEGACY_AXES = ("verifiable", "failcost", "volume", "depth")
EXT_AXES = (
    "handoff_cost",
    "spec_readiness",
    "decomposability",
    "context_dependency",
    "uniformity",
    "verifier_available",
    "task_family",
    "role",
    "quota_state",
    "rollout_stage",
    "task_origin",
)
REQUIRED_EXT_AXES = (
    "handoff_cost",
    "spec_readiness",
    "decomposability",
    "context_dependency",
    "verifier_available",
)


class PlanError(Exception):
    pass


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json(value: object) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def safe_label(value: object, field: str) -> str:
    if not isinstance(value, str) or not value or len(value) > 160:
        raise PlanError(f"{field} must be a non-empty string of at most 160 characters")
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise PlanError(f"{field} must be a single-line control-free string")
    return value


def axis_string(
    values: object,
    order: tuple[str, ...],
    field: str,
    required: tuple[str, ...],
) -> str:
    if not isinstance(values, dict):
        raise PlanError(f"{field} must be an object")
    unknown = sorted(set(values) - set(order))
    if unknown:
        raise PlanError(f"{field} has unsupported keys: {unknown}")
    missing = [key for key in required if values.get(key) in (None, "")]
    if missing:
        raise PlanError(f"{field} missing required axes: {missing}")
    return ",".join(f"{key}={values[key]}" for key in order if values.get(key) is not None)


def load_spec(path: Path) -> tuple[dict, bytes]:
    if not path.is_file():
        raise PlanError(f"routing spec does not exist: {path}")
    raw = path.read_bytes()
    try:
        spec = json.loads(raw)
    except json.JSONDecodeError as error:
        raise PlanError(f"invalid routing spec JSON: {error}") from error
    if not isinstance(spec, dict):
        raise PlanError("routing spec must be a JSON object")
    if spec.get("schema_version") != ROUTING_SPEC_SCHEMA:
        raise PlanError(f"unsupported routing spec schema_version: {spec.get('schema_version')!r}")
    if spec.get("surface") != "codex":
        raise PlanError("routing spec surface must be 'codex'")
    if not isinstance(spec.get("nodes"), dict) or not spec["nodes"]:
        raise PlanError("routing spec nodes must be a non-empty object")
    return spec, raw


def recommend(router: Path, surface: str, name: str, node: object, assignment: str | None = None, producer_model: str | None = None) -> dict:
    if not isinstance(node, dict):
        raise PlanError(f"node {name} must be an object")
    display_task = safe_label(node.get("task"), f"nodes.{name}.task")
    router_task = node.get("router_task")
    if not isinstance(router_task, str) or not router_task:
        raise PlanError(f"nodes.{name}.router_task must be a non-empty string")
    role = safe_label(node.get("role"), f"nodes.{name}.role")
    axes = axis_string(
        node.get("axes"),
        LEGACY_AXES,
        f"nodes.{name}.axes",
        LEGACY_AXES,
    )
    axes_ext_values = dict(node.get("axes_ext") or {})
    axes_ext_values.setdefault("role", role)
    axes_ext = axis_string(
        axes_ext_values,
        EXT_AXES,
        f"nodes.{name}.axes_ext",
        REQUIRED_EXT_AXES,
    )
    command = [
        sys.executable,
        str(router),
        "recommend",
        router_task,
        "--surface",
        surface,
        "--axes",
        axes,
        "--axes-ext",
        axes_ext,
        "--role",
        role,
    ]
    optimization_goal = node.get("optimization_goal")
    if optimization_goal is not None:
        command.extend(("--optimization-goal", str(optimization_goal)))
    completed = subprocess.run(command, capture_output=True, text=True, shell=False)
    if completed.returncode != 0:
        raise PlanError(
            f"router failed for node {name} with status {completed.returncode}: "
            f"{completed.stderr.strip()}"
        )
    try:
        result = json.loads(completed.stdout)
    except json.JSONDecodeError as error:
        raise PlanError(f"router returned invalid JSON for node {name}: {error}") from error
    if not isinstance(result, dict):
        raise PlanError(f"router result for node {name} must be an object")
    if result.get("route") != "DIRECT":
        raise PlanError(f"router route for node {name} is not DIRECT: {result.get('route')!r}")
    if result.get("model_effort_selectable") is not True:
        raise PlanError(f"router model/effort is not selectable for node {name}")
    model = result.get("model")
    effort = result.get("effort")
    if not isinstance(model, str) or not model or not isinstance(effort, str) or not effort:
        raise PlanError(f"router omitted model or effort for node {name}")
    router_version = result.get("router_version")
    decision_source = result.get("decision_source")
    evidence_tier = result.get("evidence_tier")
    if isinstance(node.get("model"), str) and node["model"]:
        model = safe_label(node["model"], f"nodes.{name}.model")
        decision_source = "owner_pin"
    elif assignment == "work-tier":
        assigned = assign(node, producer_model)
        model = assigned["model"]
        effort = assigned["effort"]
        decision_source = "work_tier"
    if isinstance(node.get("effort"), str) and node["effort"]:
        effort = node["effort"]
        if isinstance(node.get("model"), str) and node["model"]:
            decision_source = "owner_pin"
    for field, value in (
        ("router_version", router_version),
        ("decision_source", decision_source),
        ("evidence_tier", evidence_tier),
    ):
        if not isinstance(value, str) or not value:
            raise PlanError(f"router omitted {field} for node {name}")
    recommendation = {
        "task": display_task,
        "role": role,
        "model": model,
        "effort": effort,
        "route": "DIRECT",
        "model_effort_selectable": True,
        "router_version": router_version,
        "decision_source": decision_source,
        "evidence_tier": evidence_tier,
    }
    return {
        "task": display_task,
        "role": role,
        "model": model,
        "effort": effort,
        "model_requested": model,
        "effort_requested": effort,
        "model_observed": None,
        "effort_observed": None,
        "observation_status": "requested_not_verified",
        "recommendation": recommendation,
        "recommendation_sha256": sha256_bytes(canonical_json(recommendation)),
    }


def compile_plan(router: Path, spec_path: Path) -> dict:
    if not router.is_file():
        raise PlanError(f"router does not exist: {router}")
    spec, raw_spec = load_spec(spec_path)
    assignment = spec.get("assignment")
    producers: dict[str, str] = {}
    nodes: dict[str, dict] = {}
    for name in sorted(spec["nodes"]):
        if str(name).endswith("_verifier"):
            continue
        nodes[name] = recommend(router, spec["surface"], name, spec["nodes"][name], assignment)
        producers[name] = nodes[name]["model"]
    for name in sorted(spec["nodes"]):
        if not str(name).endswith("_verifier"):
            continue
        parent = name[: -len("_verifier")]
        nodes[name] = recommend(
            router,
            spec["surface"],
            name,
            spec["nodes"][name],
            assignment,
            producers.get(parent),
        )
    versions = {entry["recommendation"]["router_version"] for entry in nodes.values()}
    if len(versions) != 1:
        raise PlanError(f"router returned inconsistent versions: {sorted(versions)}")
    compiler_source = Path(__file__).resolve()
    router_source = router.resolve()
    source_spec = spec_path.resolve()
    return {
        "schema_version": MODEL_PLAN_SCHEMA,
        "compiler": {
            "name": COMPILER_NAME,
            "version": COMPILER_VERSION,
            "source": str(compiler_source),
            "sha256": sha256_bytes(compiler_source.read_bytes()),
        },
        "router": {
            "name": ROUTER_NAME,
            "version": next(iter(versions)),
            "source": str(router_source),
            "sha256": sha256_bytes(router_source.read_bytes()),
        },
        "source_spec": {
            "source": str(source_spec),
            "sha256": sha256_bytes(raw_spec),
        },
        "nodes": nodes,
    }


def write_atomic(path: Path, value: dict) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8") + b"\n"
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        temporary.write_bytes(payload)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()
    return sha256_bytes(payload)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--router", required=True)
    parser.add_argument("--spec", required=True)
    parser.add_argument("--output", required=True)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    try:
        plan = compile_plan(Path(args.router), Path(args.spec))
        plan_hash = write_atomic(Path(args.output), plan)
    except PlanError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(json.dumps({
        "ok": True,
        "output": str(Path(args.output).resolve()),
        "model_plan_sha256": plan_hash,
        "nodes": len(plan["nodes"]),
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
