# graph-run 플러그인 설계 (2026-08-21)

## 목적
Claude Code에서 "그래프 엔지니어링"(노드=격리 컨텍스트 작업 단위, 에지=코드가 결정하는 흐름, 상태=컨텍스트 밖 파일)을 **어떤 과제에든 재사용**할 수 있게 플러그인으로 묶는다. 1차 사용자는 제작자 본인(반복 재사용), 2차는 영상 시청자(마켓플레이스 설치).

## 비목표
웹 UI · LangGraph 호환 · 자동 업데이트 훅 · 도메인별 완성 파이프라인 내장. 여행 KML 예제는 촬영 후 별건으로 추가.

## 설계 원칙 (사용자 명시)
1. **하드코딩 금지, 확장 우선.** 노드 유형·판정 규칙·파일 경로를 고정 목록으로 두지 않는다. 문서는 "계약·축·질문"만 정하고, 구체 판단은 모델이, 구체 값은 설정이 가진다.
2. **판단은 모델에, 신뢰성은 코드에.** 기계 체크(존재·개수·grep·스키마 검증)는 bash/JS, 흐름 분기는 스크립트 `if/catch`, 내용 판단만 LLM 노드.
3. **사람 게이트는 그래프 밖.** 승인·실기기 확인은 Workflow 호출 전후의 메인 세션에서.

## 저장소 구조 (`~/ai-folder/dev/graph-run`, GitHub `netwaif/graph-run`, loadout 틀)
```
.claude-plugin/marketplace.json
plugins/graph-run/
  .claude-plugin/plugin.json
  skills/graph-run/
    SKILL.md
    references/fit-criteria.md      # 적합성 판정 축·질문 (규칙 엔진 아님)
    references/principles.md        # 3요소 계약, 데이터 결정 팬아웃, 검수 격리, 금지
    references/tool-rules.md        # Workflow 도구 고유 규칙
    references/state-contract.md    # run-state 최소 필드 + 재개 절차
    templates/blocks.js             # 조립 블록 함수 모음
    templates/workflow.template.js  # meta + 빈 본문 + 블록 import 예시
    templates/run-state.json
    templates/checklist.md
    scripts/scaffold.py             # 결정적 설치기
    scripts/check_script.sh         # node --check + meta 리터럴 검증
  examples/README.md                # 예제 등록 규약 (폴더 추가 = 등록)
tests/test_scaffold.py
docs/superpowers/specs/
README.md · LICENSE · CHANGELOG.md
```

## `/graph-run <과제>` 흐름
0. **적합성 판정** — `fit-criteria.md`의 축("흐름 결정이 데이터에 따라 갈리는가", "fail 원인별 경로가 다른가", "중단 후 재개가 필요한가", "노드 간 격리가 품질에 기여하는가" 등)을 과제에 대조. 결과는 4갈래: 일반 세션 권고 / 루프 권고 / 서브에이전트 팬아웃 권고 / 그래프 진행. 경계면 `AskUserQuestion`. **어느 경우든 근거 항목을 명시**하고, 부적합이면 더 가벼운 방법을 제시하고 종료(스캐폴드 안 깖).
1. **설계 제시** — 노드 표(이름·입력·출력 schema·격리 이유), 에지(코드 분기·fail_class별 경로), 상태 필드, 사람 게이트 목록, 기계 체크 목록, 규모 추정(에이전트 수).
2. **승인 게이트** — `AskUserQuestion`. 수정 요청 → 1로.
3. **설치·작성** — `scaffold.py`로 뼈대 설치 → 템플릿을 설계대로 채운 스크립트 작성 → `check_script.sh` 드라이 체크.
4. **실행** — `Workflow({name})`. 반환 즉시 runId·transcriptDir를 run-state에 기록, journal.jsonl 복사.
5. **보고** — 결과 요약 + 코드로 처리한 조정 목록 + 재개 방법(`resumeFromRunId`).

## 구성 요소 계약
### fit-criteria.md
- 축 목록(각 축: 이름·판정 질문·있을 때/없을 때 신호). 축 추가 = 항목 추가.
- 4갈래 출력 형식. 키워드 매칭·점수 임계값 같은 기계 규칙을 두지 않는다.

### principles.md
- 노드 계약: 격리 입력(메이커 로그 미전달), 구조화 출력, 검수 노드는 `fail_class` 포함.
- 에지 계약: 분기는 스크립트 코드. classify/router 에이전트 노드 금지.
- 상태 계약: 워크플로우 밖 사실만 run-state, 안 사실은 journal.jsonl.
- 데이터 결정 팬아웃: 노드 수는 입력이 정한다. 판단 불필요 건은 LLM 미경유.
- 금지: 무조건 재시도, 모델 한 종으로 메이커·검수 공유(가능하면 모델 분리), 배리어 남용.

### tool-rules.md
medium 규모 권고, `Date.now()/Math.random()/new Date()` throw, `resumeFromRunId`, `meta` 순수 리터럴, schema 출력, `null` 반환 처리, `log()`로 누락 보고.

### state-contract.md
run-state.json **최소 필드**: `task`, `phase`, `gates{}`, `artifacts{}`, `runs[]`(runId·transcriptDir·summary). 그 외 자유 확장. 재개 절차: run-state 읽기 → 마지막 run의 runId로 resume.

### templates/blocks.js (조립 블록, 확장 가능)
- `verdictSchema(extra={})` — `{pass, fail_class, notes, ...extra}` JSON Schema
- `routeByFailClass(verdict, handlers, fallback)` — handlers 맵 기반 분기
- `withRetry(fn, {cap, onFail})` — 지적 첨부 재시도, 캡 초과 시 fail_class 반환
- `dedupBy(items, keyFn)` — seen 기반
- `fanoutByData(items, predicate, mkAgent)` — 판단 필요한 건만 agent
- `reportDropped(label, before, after)` — `log()` 누락 보고
블록은 순수 함수, 파일에 추가하면 템플릿에서 바로 쓸 수 있다.

### templates/workflow.template.js
`meta` 리터럴 + 블록 사용 예시 주석 + 빈 본문. 도메인 내용 없음.

### scripts/scaffold.py
- 인자: `--target <dir> --task <name> [--config graph-run.config.json]`
- 설정 키(기본값 내장, 설정으로 덮어씀): `workflows_dir(.claude/workflows)`, `tasks_dir(tasks)`, `state_file(run-state.json)`, `artifacts_dir(artifacts)`
- 동작: 디렉터리 생성, 템플릿 복사(**기존 파일은 절대 덮어쓰지 않음**), run-state 초기화. 멱등. 표준 출력에 생성/건너뜀 목록.

### examples/
`examples/<name>/README.md` + 스크립트·채점표·실행 기록. SKILL.md는 `examples/*/README.md`를 동적으로 나열(고정 목록 없음).

## 오류 처리
- 부적합 과제 → 권고 후 정상 종료(에러 아님).
- 드라이 체크 실패 → 실행 금지, 스크립트 수정 루프.
- Workflow 반환 null/부분 → run-state에 기록, journal 기준 보고, 재개 안내.
- scaffold 충돌(파일 존재) → 건너뜀 + 보고, 덮어쓰기 플래그 없음(의도적).

## 테스트
- `tests/test_scaffold.py`: 신규 설치, 재실행 멱등, 기존 파일 보존, 설정 덮어쓰기 경로.
- `check_script.sh`: 템플릿 통과.
- 스모크: 더미 과제로 `/graph-run` 1회 실행(설계→승인→실행 경로 통과, 에이전트 2~3개).

## 후속 (이 저장소 밖)
타워 `SESSION.md`·제작 폴더 `goal-prompt.md`·`video-brief.md`에 "배포물 + 마지막 챕터(시청자 적용·부적합 과제 돌려보내기 장면)" 범위 추가.
