# graph-run

Claude Code용 그래프 엔지니어링 실행기. `/graph-run:graph-run <과제>` 한 줄로 **적합성 판정 → 노드·에지·상태 설계 → 승인 → Workflow 실행·재개**.

## 요구 사항
Python 3 (`scripts/scaffold.py`) · Node 22 이상 (`scripts/check_script.sh`의 `node --check`).

## 설치
마켓플레이스 경로(공개 후 사용 가능):
```
/plugin marketplace add netwaif/graph-run
/plugin install graph-run@graph-run
```
로컬에서 바로 쓰려면 이 저장소 폴더를 마켓플레이스로 등록한다:
```
/plugin marketplace add ~/ai-folder/dev/graph-run
/plugin install graph-run@graph-run
```

## 사용
```
/graph-run:graph-run 유튜브 영상 한 편 준비물 6종 만들기
```
플러그인 스킬이라 슬래시 명령은 `/graph-run:graph-run` 형태다. "그래프로 돌려줘", "이 작업 그래프에 맞아?" 같은 자연어 요청으로도 스킬이 트리거된다.

과제가 그래프에 맞지 않으면(데이터에 따라 흐름이 갈리지 않으면) 더 가벼운 방법을 권고하고 끝난다.

## 설정
대상 폴더에 `graph-run.config.json`을 두고 `--config`로 넘기면 경로를 바꿀 수 있다. 다섯 키만 인식하며, 값은 대상 폴더 안의 상대 경로여야 한다(절대 경로·상위 탈출은 거부). 모르는 키는 stderr에 경고만 내고 진행한다.

| 키 | 기본값 | 뜻 |
|---|---|---|
| `workflows_dir` | `.claude/workflows` | 워크플로우 스크립트 폴더 |
| `tasks_dir` | `tasks` | task 루트 폴더 |
| `state_dir` | `state` | task 안의 상태 폴더 |
| `artifacts_dir` | `artifacts` | task 안의 산출물 폴더 |
| `state_file` | `run-state.json` | run-state 파일 이름 |

```json
{ "workflows_dir": ".claude/workflows", "tasks_dir": "tasks" }
```

## 무엇이 들어 있나
- `skills/graph-run/SKILL.md` — 6단계 절차
- `references/` — 판정 축 · 3요소 계약 · Workflow 도구 규칙 · run-state 계약
- `templates/` — 조립 블록(`blocks.js`) · 워크플로우 템플릿 · run-state · 채점표 뼈대
- `scripts/scaffold.py` — 결정적 설치기(기존 파일 보존, 경로 설정 가능)
- `examples/` — 폴더 추가 = 예제 등록

## 테스트
`tests/run.sh` — 결정적·오프라인.

## 라이선스
MIT
