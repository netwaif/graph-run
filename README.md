# graph-run

Claude Code와 Codex용 그래프 엔지니어링 실행기. 한 스킬로 **적합성 판정 → 노드·에지·상태 설계 → 승인 → 호스트별 실행·재개**를 제공한다.

## 요구 사항
Python 3 (`scripts/scaffold.py`) · Node 22 이상 (`check_script.sh`, Codex runner) · Codex 경로는 설치된 `codex` CLI.

## 설치

Claude Code:

```
/plugin marketplace add netwaif/graph-run
/plugin install graph-run@graph-run
```

Codex:

```sh
codex plugin marketplace add netwaif/graph-run
codex plugin add graph-run@graph-run
```

로컬에서 바로 쓰려면 각 호스트의 marketplace add 명령에 이 저장소 경로를 넘긴다. `.claude-plugin/plugin.json`과 `.codex-plugin/plugin.json`을 함께 유지한다.

Claude Code 로컬 예:

```
/plugin marketplace add ~/ai-folder/dev/graph-run
/plugin install graph-run@graph-run
```

Codex 로컬 예:

```sh
codex plugin marketplace add /absolute/path/to/graph-run
codex plugin add graph-run@graph-run
```

## 사용

Claude Code:

```
/graph-run:graph-run 유튜브 영상 한 편 준비물 6종 만들기
```

Codex:

```text
$graph-run 유튜브 영상 한 편 준비물 6종 만들기
```

Claude Code는 내장 `Workflow(...)`를 사용한다. Codex는 Workflow 도구 대신 dependency-free `scripts/codex_runner.mjs`가 같은 Workflow JS 방언을 감싸고, 각 `agent()`를 ephemeral `codex exec` child로 실행한다. 두 호스트 모두 "그래프로 돌려줘", "이 작업 그래프에 맞아?" 같은 자연어 요청으로도 스킬이 트리거된다.

과제가 그래프에 맞지 않으면(데이터에 따라 흐름이 갈리지 않으면) 더 가벼운 방법을 권고하고 끝난다.

## Codex runner 직접 호출

```sh
node plugins/graph-run/skills/graph-run/scripts/codex_runner.mjs \
  --script .claude/workflows/demo.js \
  --cwd /absolute/path/to/project \
  --args-file tasks/demo/state/args.json \
  --state-dir tasks/demo/state \
  --sandbox workspace-write \
  --codex-home /absolute/path/to/canonical-codex-home
```

`--args '<json>'`도 지원하며 `--args-file`과 동시에 쓸 수 없다. 재개는 `--resume-from <runId>`. stdout 마지막 한 줄은 JSON이고, `state-dir/runs/<runId>/` 아래에 journal, result, node/cache records, redacted command metadata와 transcripts가 남는다. prompt는 shell을 거치지 않는다.

> **신뢰 경계:** Node `vm`은 보안 샌드박스가 아니다. runner는 승인된 로컬 Workflow 스크립트만
> 실행한다. `check_script.sh`는 문법·재개 계약 가드이지 적대적 JavaScript 격리 수단이 아니다.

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
- `scripts/codex_runner.mjs` — dependency-free Codex-native Workflow host runner
- `examples/` — 폴더 추가 = 예제 등록

## 테스트
`tests/run.sh` — 결정적·오프라인.

## 라이선스
MIT
