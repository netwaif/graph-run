# SESSION — 세션 이어가기 기록

<!-- 이 파일은 다음 세션(기억 0)이 처음 읽는 유일한 문서다.
     섹션 5개는 고치거나 빼지 말 것. 갱신 규칙은 섹션마다 주석으로 표시. -->

## 목표
<!-- 이 폴더에서 하는 일. 거의 고정 — 바뀔 때만 명시적으로 수정 -->

Claude Code 마켓플레이스 플러그인 `graph-run` 제작. `/graph-run:graph-run <과제>`로 어떤 과제든 적합성 판정 → 노드·에지·상태 설계 → 승인 게이트 → Workflow 스크립트 설치·실행·재개. 스펙 `docs/superpowers/specs/2026-08-21-graph-run-plugin-design.md`, 계획 `docs/superpowers/plans/2026-08-21-graph-run-plugin.md`. 원칙: 하드코딩 금지·확장 우선, 판단은 모델에·신뢰성은 코드에, 사람 게이트는 그래프 밖. 지시는 타워 세션(Travel-Graph-KML tower)이 사용자 대리로 보낸다.

## 현재 상태
<!-- 덮어쓰기. 항상 짧게 — 지금 어디까지 왔는지 스냅샷만 -->

2026-08-21 마감: 코드 완료·GitHub 공개·v0.1.0 릴리즈(https://github.com/netwaif/graph-run). HEAD `91d4772`(master=origin), `tests/run.sh` = ALL TESTS PASS, 트리 깨끗. loadout `session-handoff` 조각 설치됨(CLAUDE.md). **로컬/GitHub 소스 설치·스모크 2건 미실행 — 사용자 손 대기.** SDD 렛저: `.superpowers/sdd/2026-08-21-graph-run-plugin/progress.md`(git-ignored).

## 다음 단계
<!-- 덮어쓰기. 첫 항목 = 다음 세션이 바로 집어들 일 -->

1. 사용자 로컬 설치·스모크 2건 결과 받기 — `/plugin marketplace add ~/ai-folder/dev/graph-run` → `/plugin install graph-run@graph-run` → 새 세션에서 `graph-run:graph-run` 표시 확인 → (a) 임시 폴더에서 `/graph-run:graph-run README 오타 고쳐줘` = 축별 근거 표 + 일반 세션 권고 + 파일 0건 (b) `/graph-run:graph-run 문장 5개를 각각 검수해 문체·사실 오류를 fail_class로 가르고, 문체 오류만 1회 수정 재시도` = 설계→승인→스캐폴드→드라이 체크→Workflow 실행→run-state `runs[0].runId` 기록. 드러난 결함은 **테스트부터 추가**해 수정·커밋.
2. CHANGELOG.md에 "로컬 설치 확인 2026-08-21" 한 줄 추가.
3. ~~GitHub push~~ 완료(2026-08-21, v0.1.0). 후속: GitHub 소스 설치 검증 `/plugin marketplace add netwaif/graph-run` → 사용자 확인 필요.
4. 여행 KML 예제 `examples/travel-kml/` — 촬영 후 타워가 넘김(폴더 추가 = 등록, SKILL.md 수정 불필요).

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
