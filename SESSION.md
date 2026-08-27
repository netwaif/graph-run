# SESSION — 세션 이어가기 기록

<!-- 이 파일은 다음 세션(기억 0)이 처음 읽는 유일한 문서다.
     섹션 5개는 고치거나 빼지 말 것. 갱신 규칙은 섹션마다 주석으로 표시. -->

## 목표
<!-- 이 폴더에서 하는 일. 거의 고정 — 바뀔 때만 명시적으로 수정 -->

Claude Code native `Workflow(...)`와 Codex native `codex_runner.mjs`를 함께 제공하는 `graph-run` 플러그인 유지·upstream. Claude는 `/graph-run:graph-run <과제>`, Codex/Hermes는 canonical `CODEX_HOME=~/.codex`의 `graph-run@graph-run` 0.3.1 runner를 사용한다. 적합성 판정 → 설계 → 승인 → 실행 → exact resume를 동일 계약으로 보존한다.

## 현재 상태
<!-- 덮어쓰기. 항상 짧게 — 지금 어디까지 왔는지 스냅샷만 -->

2026-08-26: 엔진 층(4벤더·vendor_tier·/progress)은 있다. 호스트 0–5 설계는 grok-adversarial REJECT(채택). Orca 탭 Claude Code에 인계함. 이 Hermes 세션 닫힘.

## 다음 단계
<!-- 덮어쓰기. 첫 항목 = 다음 세션이 바로 집어들 일 -->

1. Orca `✳ Claude Code`가 핸드오프를 수행 중이면 그 결과를 검증한다. 새 tmux Claude를 열지 않는다.
2. 설계 구멍 1–6을 고친 뒤에만 TDD 구현. 거절된 설계 그대로 구현 금지.
3. Maintainer issue #1 / GitHub push는 권한 있을 때만. 이번 세션 범위 아님.

## 결정 기록
<!-- 누적. 삭제 금지. 형식: - YYYY-MM-DD 한 줄 -->

- 2026-08-21 master에 직접 커밋(유일 브랜치, 타워 명시 지시), 푸시는 사용자 지시 시.
- 2026-08-21 [변경1] check_script.sh: Workflow 스크립트는 top-level await/return 방언 → 순수 `node --check` 오탐. `export ` 제거 후 async 함수로 감싼 사본 검사 + Date.now/Math.random/new Date()/require( 금지 grep + meta name/description 필수 + 문자열·주석 제거 후 순수 리터럴 검사.
- 2026-08-21 [변경2] scaffold.py: 잘못된 --config → error+exit 2, config 경로 절대/target 밖 거부, task 이름 fullmatch, artifacts 폴더도 created/skipped 출력, 미지 키 stderr 경고.
- 2026-08-21 [변경3] 템플릿 인라인 verdictSchema를 blocks.js 정본과 일치 + 동등성 테스트(test_template.py); fanoutByData 예시는 thunk 반환형.
- 2026-08-21 [변경4] fit-criteria: "점수·임계값"·"둘 이상" 수치 규칙 문구 제거(스펙의 규칙엔진 금지); principles 금지 절에 스펙 3항목(무조건 재시도/모델 공유/배리어 남용) 추가.
- 2026-08-21 [변경5] 호출형: 플러그인 스킬은 `/graph-run:graph-run`으로 노출 → README·SKILL.md에 실제 형식 명시, commands/ 추가는 이름 충돌 우려로 안 함.
- 2026-08-21 [변경6] 루트 package.json(`"type":"module"`, private) 추가 — test_blocks.mjs MODULE_TYPELESS 경고 제거. test_skill_md의 `assertRegex(..., re.M)` 오용은 `re.compile`로 교정.
- 2026-08-21 [보류1] check_script 문자열 제거기가 정규식 리터럴 안 따옴표(`/don't/`)를 인식 못 해 그 뒤 금지호출 검사 미탐(오탐 없음, 런타임 throw가 최종 방어).
- 2026-08-21 [보류2] 문자열 안 `\`+개행 시 금지호출 줄번호 1 어긋남.
- 2026-08-21 [보류3] meta 필수 키 검사 `name:`이 비앵커 매치(filename: 도 통과).
- 2026-08-21 [보류4] artifacts 경로에 파일이 있으면 exit 2(raw OSError 메시지).
- 2026-08-21 [보류5] README "Node 22 이상"은 과한 명시(실제 요구는 더 낮음).
- 2026-08-21 [보류6] frontmatter·plugin.json·marketplace.json의 "/graph-run <과제>"는 자연어 트리거 문구로 유지.
- 2026-08-21 [보류7] meta 순수 리터럴 휴리스틱 한계(식별자 참조 `name: N` 미탐 — 계획 그대로).
- 2026-08-21 [보류8] CHANGELOG "로컬 설치 확인" 줄은 스모크 후 추가.
- 2026-08-21 loadout `session-handoff` 조각만 담음(CLAUDE.md 신설, 다른 조각 없음) — 이 세션은 타워 지시를 받는 구현 세션.
- 2026-08-21 GitHub 공개·v0.1.0 릴리즈 — https://github.com/netwaif/graph-run / https://github.com/netwaif/graph-run/releases/tag/v0.1.0 (사용자가 권한 승인 후 이 세션에서 실행).
- 2026-08-25 Claude native를 보존하면서 Codex-native runner/model-plan/events/exact-resume를 0.3.1로 확정. Hermes는 Claude 포맷을 복제하지 않고 native Codex plugin으로 연결한다.
- 2026-08-25 current account `Gforce10-design`의 `netwaif/graph-run` 권한은 pull=true/push=false. issue #1 제출은 완료했지만 push/PR/adoption은 주장하지 않는다.
- 2026-08-26 모델=어느 뇌, effort=사고 깊이. 같은 방향 묶지 않음. 검수는 다른 눈+그중 cheapest_of.
- 2026-08-26 호스트 0–5 설계 REJECT(채택 구멍 6). scaffold 빈 js+compile skip 교착.
- 2026-08-26 graph-run 인계는 새 tmux가 아니라 이미 열린 Orca 탭 Claude Code.
- 2026-08-26 `/progress`는 공개 IA 매핑. Claude 위젯 복제 아님.

## 파일 흔적
<!-- 누적. 만든/고친 파일의 경로를 그대로 적는다. "설정 파일 고침" 같은 산문 금지 -->
<!-- 형식: - `경로` 무엇을 (함수명·핵심 식별자 포함) -->

- `docs/superpowers/specs/2026-08-21-graph-run-plugin-design.md` 설계 스펙(권위)
- `docs/superpowers/plans/2026-08-21-graph-run-plugin.md` 구현 계획 Task 1~7
- `.claude-plugin/marketplace.json`, `.agents/plugins/marketplace.json`, `plugins/graph-run/.claude-plugin/plugin.json` 플러그인 메타(graph-run 0.1.0, netwaif)
- `plugins/graph-run/skills/graph-run/SKILL.md` 6단계 절차(0 판정→5 보고), 호출형 `/graph-run:graph-run`
- `plugins/graph-run/skills/graph-run/references/fit-criteria.md` 축 5개·4갈래 출력
- `plugins/graph-run/skills/graph-run/references/principles.md` 노드·에지·상태 계약, 금지 6항목
- `plugins/graph-run/skills/graph-run/references/tool-rules.md` Workflow 도구 규칙
- `plugins/graph-run/skills/graph-run/references/state-contract.md` run-state 최소 필드·재개(resumeFromRunId)
- `plugins/graph-run/skills/graph-run/templates/blocks.js` verdictSchema·routeByFailClass·withRetry·dedupBy·fanoutByData·reportDropped
- `plugins/graph-run/skills/graph-run/templates/workflow.template.js` meta 리터럴 + 블록 인라인 + 빈 본문(`__TASK__`)
- `plugins/graph-run/skills/graph-run/templates/run-state.json`, `templates/checklist.md` 초기 상태·채점표 뼈대
- `plugins/graph-run/skills/graph-run/scripts/scaffold.py` `scaffold(target, task, config)`, `DEFAULTS`, `_check_config_paths`, `_place`, `_place_dir`
- `plugins/graph-run/skills/graph-run/scripts/check_script.sh` 드라이 체크(async 래핑 node --check, 금지호출, meta 리터럴·필수 키)
- `plugins/graph-run/examples/README.md` 예제 등록 규약
- `tests/run.sh`, `tests/test_meta.py`, `tests/test_scaffold.py`, `tests/test_blocks.mjs`, `tests/test_check_script.py`, `tests/test_template.py`, `tests/test_references.py`, `tests/test_skill_md.py`
- `README.md`, `LICENSE`(MIT 2026 netwaif), `CHANGELOG.md`, `.gitignore`, `package.json`
- `SESSION.md` 이 파일
- `CLAUDE.md` loadout session-handoff 마커 블록(세션 시작/마감 절차)
- `SESSION.template.md` loadout 딸린 템플릿(원본 양식, 수정 금지)
- `plugins/graph-run/skills/graph-run/scripts/codex_runner.mjs` CodexChild v0.3.1 runner
- `plugins/graph-run/skills/graph-run/scripts/codex_model_plan.py` external-router model plan compiler
- `tests/test_codex_runner.py`, `tests/test_codexchild_v031_repair.py`, `tests/test_codex_model_plan.py` Codex native/runtime regressions
- `reports/codexchild-v0.3.1/maintainer-handoff/` permission packet, bundle, patches, fresh-apply proof
- `plugins/graph-run/skills/graph-run/scripts/vendor_tier.py` `assign`/`cheapest_of`/`evaluator_pairs`
- `plugins/graph-run/skills/graph-run/scripts/workflow_progress.py` `/progress` IA
- `.hermes/plans/2026-08-26_190041-graph-run-host-0-5.md` 호스트 설계(REJECT)
- `.hermes/plans/2026-08-26T19-57-30+0900-COMPRESSION_PACKET.md` SHA ad6999338a5581704a289d4b421df67916b50ad37c2169cf953b31522ba7d758
- `.hermes/plans/2026-08-26-claude-handoff.md` Orca Claude 인계
- `/Users/gimsuyeong/Documents/Syncthings/옵시디언/나의 제2의 뇌/00. 지식 위키/raw/dev/2026-08-26-graph-run-host-0-5.md` AlphaVaults raw
