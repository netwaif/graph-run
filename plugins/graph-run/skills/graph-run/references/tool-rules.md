# Workflow 도구 고유 규칙 (어기면 실행 전에 깨진다)

- `export const meta = { name, description, phases }`는 **순수 리터럴**. 변수·함수 호출·템플릿 보간 금지. `check_script.sh`가 검사.
- 스크립트 안에서 `Date.now()`·`Math.random()`·무인자 `new Date()`는 throw된다(재개 보호). 타임스탬프는 `args`로 넣거나 반환 뒤 바깥에서 찍는다.
- `import`/`require` 불가. 블록은 스크립트 본문에 복사(템플릿에 이미 복사돼 있음).
- `agent()`는 사용자가 스킵하거나 API 오류면 `null`을 반환한다 — `.filter(Boolean)` 필수. `parallel()`의 thunk가 throw하면 그 자리가 `null`.
- `schema` 옵션으로 구조화 출력을 강제한다. 검수 노드는 `verdictSchema()` 기반.
- 규모: 기본 guideline medium(에이전트 15개 미만). 큰 과제는 Workflow를 단계별로 나눠 호출한다(한 Workflow에 합치지 않는다).
- `pipeline()`이 기본. `parallel()` 배리어는 전체 결과가 필요할 때만.
- 반환값·`runId`·`transcriptDir`는 호출 직후 run-state에 기록한다. `journal.jsonl`이 노드별 결과의 정본.
- 재개는 `Workflow({scriptPath, resumeFromRunId})`. 같은 스크립트+args면 캐시 100% 히트.
- `phase` 옵션으로 진행 그룹을 명시한다(`pipeline` 안에서 전역 `phase()`는 경합).
- 누락·절삭은 `log()`로 보고한다.
