#!/usr/bin/env python3
"""DESIGN JSON → `.claude/workflows/<task>.js` 결정적 컴파일러.

승인(OWNER)은 이 컴파일러의 기계 조건이다:
- `--approval` JSON의 `owner_approved`가 true가 아니면 거부(OWNER_NOT_APPROVED).
- `approval.task`가 `--task`와 다르면 거부(APPROVAL_TASK_MISMATCH).
- `approval.design_sha256`이 설계의 canonical SHA와 다르면 거부(DESIGN_SHA_MISMATCH).
  승인 후 모델 치환 등 어떤 설계 변경도 여기서 막힌다.

출력 파일 규칙(scaffold 교착 해소):
- 없으면 생성(`created`), scaffold가 깐 빈 템플릿 본문 그대로면 채움(`filled`),
  그 외(사람 수정본·이전 컴파일 산출물)는 거부(WORKFLOW_BODY_MODIFIED). 덮어쓰기 플래그 없음.

생성물 계약:
- 도메인 문장을 발명하지 않는다. 프롬프트 = 행의 name + input(+ 팬아웃 항목 input).
- 팬아웃 predicate는 `needsJudgment === true`(명시 opt-in). 노드별 코드는 행 단위 unroll.
- 모르는 `fail_class`는 성공이 아니다 — 결과가 `fail_closed: UNHANDLED_FAIL_CLASS`로 남는다.
- 인라인 model 없음. 배분(vendor_tier.assign, producer 제외 다른 눈)은 compile receipt에 기록.
- 성공 시 lifecycle-state에 OWNER_GATE PASS + 승인 파일 bytes SHA 영수증을 쓴다(런 2 게이트).
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATES = HERE.parent / "templates"
CHECK_SCRIPT = HERE / "check_script.sh"

sys.path.insert(0, str(HERE))
from vendor_tier import assign  # noqa: E402

_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
NODE_FIELDS = ("name", "input", "schema", "model", "isolation", "count_source")


class CompileRefused(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code


def canonical_sha(design: dict) -> str:
    blob = json.dumps(design, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def load_design(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and "nodes" in data and "edges" in data:
        return data
    if isinstance(data, dict):
        nested = data.get("result")
        if isinstance(nested, dict) and isinstance(nested.get("design"), dict):
            return nested["design"]
        if isinstance(data.get("design"), dict):
            return data["design"]
    raise CompileRefused("DESIGN_INVALID", f"design JSON에 nodes/edges가 없습니다: {path}")


def validate_design(design: dict) -> None:
    nodes = design.get("nodes")
    edges = design.get("edges")
    if not isinstance(nodes, list) or not nodes:
        raise CompileRefused("DESIGN_INVALID", "nodes는 비어 있지 않은 배열이어야 합니다")
    if not isinstance(edges, list):
        raise CompileRefused("DESIGN_INVALID", "edges는 배열이어야 합니다")
    seen = set()
    for row in nodes:
        if not isinstance(row, dict):
            raise CompileRefused("DESIGN_INVALID", "node 행은 객체여야 합니다")
        for field in NODE_FIELDS:
            if not isinstance(row.get(field), str) or not row[field].strip():
                raise CompileRefused("DESIGN_INVALID", f"node 필드가 비었습니다: {field}")
        if not _NAME_RE.fullmatch(row["name"]):
            raise CompileRefused("DESIGN_INVALID", f"node 이름이 올바르지 않습니다: {row['name']!r}")
        if row["name"] in seen:
            raise CompileRefused("DESIGN_INVALID", f"node 이름 중복: {row['name']!r}")
        seen.add(row["name"])
    for edge in edges:
        if not isinstance(edge, dict):
            raise CompileRefused("EDGE_FAIL_CLASS_INVALID", "edge 행은 객체여야 합니다")
        fail_class = edge.get("fail_class")
        if not isinstance(fail_class, str) or not fail_class.strip():
            raise CompileRefused("EDGE_FAIL_CLASS_INVALID", f"fail_class가 비었습니다: {fail_class!r}")
        if not isinstance(edge.get("route"), str) or not edge["route"].strip():
            raise CompileRefused("EDGE_FAIL_CLASS_INVALID", f"route가 비었습니다: {edge.get('route')!r}")


def check_approval(approval_path: Path, task: str, design: dict) -> None:
    try:
        approval = json.loads(approval_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise CompileRefused("APPROVAL_INVALID", f"approval을 읽을 수 없습니다: {error}")
    if not isinstance(approval, dict):
        raise CompileRefused("APPROVAL_INVALID", "approval은 JSON 객체여야 합니다")
    if approval.get("task") != task:
        raise CompileRefused("APPROVAL_TASK_MISMATCH", f"approval.task={approval.get('task')!r} != --task={task!r}")
    if approval.get("owner_approved") is not True:
        raise CompileRefused("OWNER_NOT_APPROVED", "approval.owner_approved가 true가 아닙니다")
    expected = canonical_sha(design)
    if approval.get("design_sha256") != expected:
        raise CompileRefused(
            "DESIGN_SHA_MISMATCH",
            f"승인된 표의 SHA {approval.get('design_sha256')!r}와 설계 canonical SHA {expected} 불일치",
        )


def is_code_node(node: dict) -> bool:
    """model이 'none'으로 시작하는 행은 결정적 코드 칸 — LLM을 태우지 않는다."""
    return node["model"].strip().lower().startswith("none")


def assign_verifier(node: dict) -> dict:
    evaluator = {
        "task": f"{node['name']} verify",
        "role": "EVALUATOR",
        "axes": {"verifiable": "yes", "failcost": "mid", "volume": "low", "depth": "mid"},
        "axes_ext": {"task_family": "evaluation", "role": "EVALUATOR"},
    }
    return assign(evaluator, producer_model=node["model"])


def _js(value: str) -> str:
    """JS 문자열 리터럴(json.dumps는 유효한 JS 리터럴을 낸다)."""
    return json.dumps(value, ensure_ascii=False)


def generate(task: str, design: dict, assignments: dict) -> str:
    lines: list = []
    push = lines.append
    push(f"export const meta = {{ name: {_js(task)}, description: {_js(task + ' domain graph')}, phases: ['Make'] }}")
    push("")
    push("// graph-run compile_workflow.py 산출물 — 설계 표 밖의 도메인 문장 없음.")
    push("// 손으로 고치면 다음 compile은 WORKFLOW_BODY_MODIFIED로 거부된다(덮어쓰지 않음).")
    declared = sorted({edge["fail_class"].strip() for edge in design["edges"]})
    fail_desc = (
        "실패 원인 분류. 반드시 설계 에지에 선언된 값 중 하나만 사용: "
        + ", ".join(declared)
        + ". pass면 빈 문자열. 목록 밖 값은 라우팅되지 않고 fail-closed 처리된다"
    )
    push(f"const MAKER = {{ type: 'object', required: ['pass', 'fail_class', 'notes'], properties: {{ pass: {{ type: 'boolean' }}, fail_class: {{ type: 'string', description: {_js(fail_desc)} }}, notes: {{ type: 'string' }} }} }}")
    push("const VERIFY = { type: 'object', required: ['pass', 'notes'], properties: { pass: { type: 'boolean' }, notes: { type: 'string' } } }")
    push("")
    push("// 블록 인라인 사본(정본: templates/blocks.js)")
    push("function routeByFailClass(verdict, handlers, fallback) {")
    push("  if (verdict && verdict.pass) return { routed: 'pass' }")
    push("  const h = handlers && handlers[verdict?.fail_class]")
    push("  if (h) return h(verdict)")
    push("  if (fallback) return fallback(verdict)")
    push("  return { routed: 'unhandled', fail_class: verdict?.fail_class }")
    push("}")
    push("function fanoutByData(items, predicate, mkAgent) {")
    push("  const auto = []; const spawned = []")
    push("  items.forEach((it, i) => { if (predicate(it, i)) spawned.push(mkAgent(it, i)); else auto.push(it) })")
    push("  return { auto, spawned }")
    push("}")
    push("")
    push("phase('Make')")
    push("const items = Array.isArray(args.items) ? args.items : []")
    push("const auto = []")
    push("const results = []")
    push("const unhandled = []")
    push("const handlers = {")
    for edge in design["edges"]:
        label = f"edge {edge['fail_class']}: {edge['route']}"
        push(f"  {_js(edge['fail_class'])}: (v) => {{ log({_js(label)}); return {{ routed: {_js(edge['fail_class'])} }} }},")
    push("}")
    push("const route = (verdict) => routeByFailClass(verdict, handlers, (v) => {")
    push("  unhandled.push(String((v && v.fail_class) || ''))")
    push("  return { routed: 'unhandled', fail_class: v && v.fail_class }")
    push("})")
    for index, node in enumerate(design["nodes"]):
        name = node["name"]
        verifier_name = f"{name}_verifier"
        maker_prompt = f"{name}\n{node['input']}"
        push("")
        push(f"// node {name} — isolation: {node['isolation']} / count: {node['count_source']}")
        if is_code_node(node):
            # 결정적 코드 칸: 컴파일러는 로직을 발명하지 않는다 — 자리와 기록만 만들고 사람이 채운다.
            push(f"log({_js('code node ' + name + ': ' + node['input'])})")
            push(f"results.push({{ node: {_js(name)}, code: true }})")
            continue
        if node["count_source"] == "fixed":
            push(f"const made{index} = await agent({_js(maker_prompt)}, {{ name: {_js(name)}, task: {_js(name)}, role: 'IMPLEMENTER', schema: MAKER, phase: 'Make' }})")
            push(f"results.push({{ node: {_js(name)}, verdict: made{index} }})")
            push(f"const check{index} = await agent({_js(name + ' verify')} + '\\n' + JSON.stringify(made{index}), {{ name: {_js(verifier_name)}, task: {_js(name + ' verify')}, role: 'EVALUATOR', schema: VERIFY, phase: 'Make' }})")
            push(f"results.push({{ node: {_js(verifier_name)}, verdict: check{index} }})")
            push(f"route(made{index})")
        else:
            push(f"const fan{index} = fanoutByData(items, (x) => x.needsJudgment === true, (x) => () => agent(")
            push(f"  {_js(maker_prompt + chr(10))} + String((x && x.input) || ''),")
            push(f"  {{ name: {_js(name)}, task: {_js(name)}, role: 'IMPLEMENTER', schema: MAKER, phase: 'Make' }}")
            push("))")
            push(f"for (const passed of fan{index}.auto) auto.push(passed)")
            push(f"const made{index} = (await parallel(fan{index}.spawned)).filter(Boolean)")
            push(f"for (const verdict of made{index}) {{")
            push(f"  results.push({{ node: {_js(name)}, verdict }})")
            push(f"  const check = await agent({_js(name + ' verify')} + '\\n' + JSON.stringify(verdict), {{ name: {_js(verifier_name)}, task: {_js(name + ' verify')}, role: 'EVALUATOR', schema: VERIFY, phase: 'Make' }})")
            push(f"  results.push({{ node: {_js(verifier_name)}, verdict: check }})")
            push("  route(verdict)")
            push("}")
    push("")
    push("if (unhandled.length > 0) {")
    push("  return { ok: false, fail_closed: 'UNHANDLED_FAIL_CLASS', unhandled, auto, results }")
    push("}")
    push("return { ok: true, auto, results }")
    push("")
    return "\n".join(lines)


def pristine_template(task: str) -> str:
    return (TEMPLATES / "workflow.template.js").read_text(encoding="utf-8").replace("__TASK__", task)


def dry_check(script_text: str, out_path: Path) -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".js", dir=str(out_path.parent), delete=False, encoding="utf-8") as handle:
        temp = Path(handle.name)
        handle.write(script_text)
    try:
        completed = subprocess.run(["bash", str(CHECK_SCRIPT), str(temp)], capture_output=True, text=True)
        if completed.returncode != 0:
            raise CompileRefused("CHECK_SCRIPT_FAILED", completed.stdout + completed.stderr)
    finally:
        temp.unlink(missing_ok=True)


def compile_workflow(design_path: Path, approval_path: Path, task: str, target: Path) -> list:
    if not _NAME_RE.fullmatch(task):
        raise CompileRefused("TASK_NAME_INVALID", f"task 이름이 올바르지 않습니다: {task!r}")
    design = load_design(design_path)
    validate_design(design)
    check_approval(approval_path, task, design)

    out_rel = f".claude/workflows/{task}.js"
    out_path = target / out_rel
    mode = "created"
    if out_path.exists():
        if out_path.read_text(encoding="utf-8") == pristine_template(task):
            mode = "filled"
        else:
            raise CompileRefused(
                "WORKFLOW_BODY_MODIFIED",
                f"{out_rel}이 빈 템플릿 본문이 아닙니다. 손수정본·기존 산출물은 덮어쓰지 않습니다",
            )

    assignments = {
        node["name"]: assign_verifier(node)
        for node in design["nodes"]
        if not is_code_node(node)
    }
    script_text = generate(task, design, assignments)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    dry_check(script_text, out_path)
    out_path.write_text(script_text, encoding="utf-8")

    state_dir = target / "tasks" / task / "state"
    state_dir.mkdir(parents=True, exist_ok=True)
    design_sha = canonical_sha(design)
    receipt = {
        "task": task,
        "design_sha256": design_sha,
        "workflow": out_rel,
        "nodes": [
            (
                {
                    "name": node["name"],
                    "kind": "code",
                    "model": node["model"],
                    "count_source": node["count_source"],
                }
                if is_code_node(node)
                else {
                    "name": node["name"],
                    "kind": "agent",
                    "model": node["model"],
                    "count_source": node["count_source"],
                    "verifier_model": assignments[node["name"]]["model"],
                    "verifier_effort": assignments[node["name"]]["effort"],
                    "verifier_reason": assignments[node["name"]]["reason"],
                }
            )
            for node in design["nodes"]
        ],
        "edges": design["edges"],
    }
    receipt_rel = f"tasks/{task}/state/compile-receipt.json"
    (target / receipt_rel).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lifecycle = {
        "nodes": {
            "FIT": {"status": "PASS", "receipt_sha256": design_sha},
            "DESIGN": {"status": "PASS", "receipt_sha256": design_sha},
            "OWNER_GATE": {
                "status": "PASS",
                "receipt_sha256": hashlib.sha256(approval_path.read_bytes()).hexdigest(),
            },
        },
    }
    lifecycle_rel = f"tasks/{task}/state/lifecycle-state.json"
    (target / lifecycle_rel).write_text(json.dumps(lifecycle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return [
        f"{mode} {out_rel}",
        f"receipt {receipt_rel}",
        f"lifecycle {lifecycle_rel}",
    ]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--design", required=True, help="design.json 또는 호스트 result.json")
    parser.add_argument("--approval", required=True, help="approval.json (task·design_sha256·owner_approved)")
    parser.add_argument("--task", required=True)
    parser.add_argument("--target", required=True, help="대상 프로젝트 폴더")
    args = parser.parse_args(argv)
    try:
        lines = compile_workflow(Path(args.design), Path(args.approval), args.task, Path(args.target))
    except CompileRefused as refused:
        print(f"error: {refused}", file=sys.stderr)
        return 2
    except (OSError, json.JSONDecodeError) as error:
        print(f"error: IO_INVALID: {error}", file=sys.stderr)
        return 2
    for line in lines:
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
