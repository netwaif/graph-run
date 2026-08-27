# graph-run 호스트 0~5 닫기 — 설계 rev2 (채택 구멍 1~6 반영)

> supersedes: `.hermes/plans/2026-08-26_190041-graph-run-host-0-5.md`
> (SHA `9f3cb60af0ac159ba6893d06b91d1e304f8ae2bd573e23c000c7026f1235b65e`, 리뷰 REJECT).
> 리뷰 정본: `/Users/gimsuyeong/Developer/VibeCoding-worktrees/e2-e8-dept-live-graph-control-20260826/tasks/20260826-graph-run-host-05-design-review/result.md`
> (SHA `f655b45b2bc159cf0a457cc0587d41e1edf6394f0b823801909fe4d477d4bce2`).
> 그 문서의 채택 구멍 6개를 아래에 전부 기계 조건으로 고쳤다. 나머지 구조(런 1 호스트 / 런 2 도메인,
> 컴파일러, 채팅 표 정본 = result.json)는 거절본을 계승한다.

## 구멍별 수정 (설계 결정)

### 1. 부적합 FIT은 그 자리에서 종료 — 4갈래 밖은 fail-closed

- FIT 스키마의 `verdict`는 **enum** `['session','loop','subagent','graph']`. 러너의 구조화 출력
  검증이 enum을 강제하므로, 4갈래 밖 문자열(`graph-ish` 등)은 `STRUCTURED_OUTPUT_SCHEMA_MISMATCH`로
  노드 실패 = 런 실패다. 산문 판정 금지.
- `verdict !== 'graph'`이면 DESIGN 에이전트를 **한 번도 부르지 않고** `{ stop: 'not-graph', fit, fit_verifier }`로
  정상 종료(에이전트 호출 수 = FIT P+V 2회).
- `axes`가 정확히 5개가 아니면 `{ stop: 'fit-axes-missing', ... }`로 DESIGN 전 종료.

### 2. OWNER는 compile과 런 2의 기계 조건

- 호스트는 `owner_approved`를 **읽지 않는다**. DESIGN verifier PASS 후 항상
  `{ waiting: 'OWNER_GATE', fit, fit_verifier, design, design_verifier }`로 멈춘다.
  lifecycle-state에 OWNER PASS가 미리 있어도 호스트 동작은 같다(호스트는 FIT/DESIGN만).
- 승인 실물은 `approval.json`: `{ task, design_sha256, owner_approved: true, approved_by, approved_at }`.
- `compile_workflow.py`는 `--approval` 없이는 돌지 않고, 다음이면 exit 2 + stderr 코드로 거부한다:
  - `owner_approved !== true` → `OWNER_NOT_APPROVED`
  - `approval.task !== --task` → `APPROVAL_TASK_MISMATCH`
  - `approval.design_sha256 !== canonical_sha(design)` → `DESIGN_SHA_MISMATCH`
- compile 성공 시 `tasks/<task>/state/lifecycle-state.json`에
  `OWNER_GATE: { status: 'PASS', receipt_sha256: sha256(approval.json 파일 bytes) }`를 쓴다.
- 런 2는 `--require-lifecycle` + 그 `--lifecycle-state`로만 돈다. 러너는 비-lifecycle phase의
  `agent()`를 OWNER_GATE PASS 없이는 `OWNER_GATE_NOT_PASSED`로 거부한다(런너 HEAD에 이미 있음).

### 3. scaffold 교착 해소 — 빈 템플릿 본문일 때만 채움

- `scaffold.py`는 그대로(기존 파일 절대 미덮어쓰기).
- `compile_workflow.py`의 출력 파일 규칙:
  - 없음 → 생성, stdout `created <relpath>`
  - 존재하고 내용이 **scaffold가 깐 원본 템플릿 렌더와 바이트 동일** → 본문 채움, stdout `filled <relpath>`
  - 그 외(사람이 고친 파일, 이전 compile 산출물 포함) → exit 2 + `WORKFLOW_BODY_MODIFIED`, 파일 불변.
- 덮어쓰기 플래그 없음. 재컴파일하려면 파일을 지우고 승인부터 다시.

### 4. 채팅 표와 compile 입력을 SHA로 묶음

- 표 정본 = 호스트 런 `result.json`의 `result.fit.axes` / `result.design.nodes`. 브리지는 이 JSON을
  그대로 표로 찍는다(산문 재구성 금지).
- 승인은 그 design의 **canonical SHA**(`json.dumps(design, sort_keys, separators=(",",":"), ensure_ascii=False)`의
  sha256)를 `approval.design_sha256`으로 고정한다.
- compile은 입력 design을 같은 방식으로 해시해 대조한다. 승인 후 모델 치환 등 어떤 변경도
  `DESIGN_SHA_MISMATCH`로 거부된다. compile receipt(`tasks/<task>/state/compile-receipt.json`)에
  `design_sha256`과 노드별 최종 model/verifier_model을 남긴다.

### 5. fanout은 명시 opt-in — 인덱스 결합 금지

- predicate는 `x.needsJudgment === true`. **명시적으로 참일 때만** spawn. `!== false`(기본 전부 spawn) 금지.
- 미표시·false 항목은 `auto`로 통과하고 결과에 포함된다.
- 컴파일러는 노드별 코드를 **행 단위로 풀어서** 생성한다(per-node unroll). 아이템 인덱스 `i`로
  `nodes[i]`를 고르는 코드 생성 금지.

### 6. 모르는 `fail_class`는 성공이 아님

- 컴파일 시점: 에지의 `fail_class`가 공백이면 `EDGE_FAIL_CLASS_INVALID`로 거부.
- 런 2 시점: `routeByFailClass`의 fallback이 미지 `fail_class`를 `unhandled[]`에 수집하고,
  하나라도 있으면 결과는 `{ ok: false, fail_closed: 'UNHANDLED_FAIL_CLASS', unhandled, ... }`.
  log-후-성공 금지. (러너 exit 0 + 결과 ok:false — 판단은 결과 소비자가 한다.)

## 구조 (거절본 계승, 수정 반영)

```text
[런 1: HOST]  host-lifecycle.js  (SCAFFOLD/EXECUTE 스텁 삭제, meta phases = FIT/DESIGN/OWNER_GATE)
  FIT  P+V(+1 retry)  → { verdict(enum 4), recommendation, axes[5] }
  부적합 → stop 종료 · axes≠5 → stop 종료
  DESIGN P+V(+1 retry) → { nodes[], edges[] }
  → 항상 { waiting: OWNER_GATE, fit, design } 로 정지

[사람] result.json의 fit.axes/design.nodes 표를 보고 승인 → approval.json (design canonical SHA 포함)

[코드]  scaffold.py --task <name>                      # 뼈대(멱등)
        compile_workflow.py --design <design|result.json> --approval approval.json
                            --task <name> --target <dir>
        # 게이트 통과 → .claude/workflows/<name>.js 생성/채움
        # + tasks/<name>/state/compile-receipt.json
        # + tasks/<name>/state/lifecycle-state.json (OWNER_GATE PASS + 영수증 SHA)
        check_script.sh .claude/workflows/<name>.js     # compile이 내부에서도 임시본으로 선검증

[런 2: DOMAIN]  codex_runner.mjs --script .claude/workflows/<name>.js
                --require-lifecycle --lifecycle-state tasks/<name>/state/lifecycle-state.json
```

- 컴파일 산출물의 `agent()`에는 인라인 `model`을 넣지 않는다. 모델·effort 배분은
  `vendor_tier.assign(evaluator_node, producer_model=행.model)`로 계산해 **receipt에 기록**하고,
  런 2에 강제하려면 기존 `codex_model_plan.py` 경로(routing spec → model-plan)를 쓴다.
  메이커와 verifier는 다른 눈: assign이 producer 모델을 후보에서 제외한다.
- 컴파일러는 도메인 문장을 발명하지 않는다. 프롬프트 = 행의 `name` + `input`(+ 팬아웃 항목의 `input`).
- 생성물 금지 토큰: `Date.now`/`Math.random`/`new Date()`/`import`/`require`. 블록은 인라인 복사.
- 컴파일 직후 임시 파일에 `check_script.sh`를 돌리고, 실패면 산출물을 남기지 않는다.

## 검증 (전부 기존 테스트 파일에 RED로 존재)

- `tests/test_host_lifecycle.py` — 구멍 1·2(호스트 측)·스텁 삭제·cheapest capable 배분.
- `tests/test_compile_workflow.py` — 구멍 2(컴파일 게이트·영수증)·3(filled/refuse)·4(SHA)·5(opt-in)·6(fail-closed),
  및 컴파일 산출물의 런 2 실행(OWNER 게이트 차단 포함).
- `bash tests/run.sh` 전체 회귀.

## 비목표 (거절본과 동일)

여행 노드 하드코딩 · Claude 위젯 픽셀 복제 · 호스트 안 도메인 팬아웃 · git push · OS/E2.
`/progress` 공개 IA 매핑은 유지.
