# graph-run

Claude Code용 그래프 엔지니어링 실행기. `/graph-run <과제>` 한 줄로 **적합성 판정 → 노드·에지·상태 설계 → 승인 → Workflow 실행·재개**.

## 설치
```
/plugin marketplace add netwaif/graph-run
/plugin install graph-run@graph-run
```

## 사용
```
/graph-run 유튜브 영상 한 편 준비물 6종 만들기
```
과제가 그래프에 맞지 않으면(데이터에 따라 흐름이 갈리지 않으면) 더 가벼운 방법을 권고하고 끝난다.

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
