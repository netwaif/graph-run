# graph-run 호스트 0–5 — Claude Code 인계

너는 Claude Code다. Hermes가 넘긴 구현 세션이다. 이 파일만 읽고 시작해도 다음 게이트가 보여야 한다.

## 목표

graph-run 플러그인이 Claude 0→5와 **같은 워크플로**로 돌아가게 한다. 칸마다 벤더·모델·effort가 섞이고, 검수는 **다른 눈 + 그중 최소 비용**. 여행 지도는 플러그인 **결과물**일 뿐, 넣지 마라.

## 작업 루트

```
/Users/gimsuyeong/Developer/graph-run-worktrees/codex-native-runtime-20260824
```

설치본 미러: `~/.codex/plugins/cache/graph-run/graph-run/0.3.1/` (구현 후 rsync, git push 금지)

## 먼저 읽을 것

1. `.hermes/plans/2026-08-26T19-57-30+0900-COMPRESSION_PACKET.md` SHA `ad6999338a5581704a289d4b421df67916b50ad37c2169cf953b31522ba7d758`
2. `.hermes/plans/2026-08-26_190041-graph-run-host-0-5.md` SHA `9f3cb60af0ac159ba6893d06b91d1e304f8ae2bd573e23c000c7026f1235b65e` — **그대로 구현 금지, REJECT됨**
3. `/Users/gimsuyeong/Developer/VibeCoding-worktrees/e2-e8-dept-live-graph-control-20260826/tasks/20260826-graph-run-host-05-design-review/result.md` SHA `f655b45b2bc159cf0a457cc0587d41e1edf6394f0b823801909fe4d477d4bce2`
4. `docs/superpowers/specs/2026-08-21-graph-run-plugin-design.md` (플러그인 0~5 정본)
5. `plugins/graph-run/skills/graph-run/SKILL.md`, `scripts/vendor_tier.py`, `templates/host-lifecycle.js`, `scripts/scaffold.py`, `scripts/codex_runner.mjs`

## 완료가 아닌 것

엔진 층만 있다. 0~5 호스트 닫기는 **설계 REJECT**. graph-run 완료라고 쓰지 마라.

있는 것: 4벤더 spawn, `vendor_tier` (다른 눈+cheapest_of), `/progress` 공개 IA, runner `--require-lifecycle`(HEAD에 있음).

`host-lifecycle.js` / `vendor_tier.py`는 워킹트리에 있으나 **git 미추적**. HEAD clone에는 없다.

## 채택된 설계 구멍 (구현 전 설계를 고칠 것)

1. 부적합 FIT도 DESIGN/OWNER로 가면 안 됨. 4갈래가 아니면 그 자리에서 종료.
2. OWNER는 compile과 run2의 **기계 조건**. `result.json`의 design SHA + receipt 없이 compile/실행 금지.
3. `scaffold.py`가 빈 `.js`를 깐 뒤 compile이 존재 시 skip하면 본문이 영원히 안 쓰임. **빈 템플릿 본문일 때만 채움**. 사람이 고친 파일은 덮지 않음.
4. 채팅에 올린 표와 compile 입력을 SHA로 묶는다. 승인 후 모델 치환으로 표를 바꾸지 마라.
5. fanout 기본은 전부 spawn이 아님. `needsJudgment`가 참일 때만. 아이템 인덱스로 `nodes[i]` 금지.
6. 모르는 `fail_class`는 성공이 아님. compile 실패 또는 run fail-closed.

Grok이 “`--require-lifecycle` 없음”은 **거짓**. runner HEAD에 있다.

## 구현 순서 (TDD, 실패 테스트 먼저)

1. 위 6구멍을 설계 문서에 반영한다. 그 전에는 프로덕션 코드 넣지 마라.
2. `host-lifecycle.js`: FIT에 `axes[]` 5개. 부적합이면 DESIGN 없이 종료. 적합이면 DESIGN 노드·에지 표 후 **항상 OWNER에서 멈춤**. SCAFFOLD/EXECUTE 스텁 에이전트 삭제.
3. `compile_workflow.py`: DESIGN JSON → `.claude/workflows/<task>.js`. `check_script.sh` 통과. Date.now/import 없음. 메이커와 verifier는 다른 모델(`vendor_tier.assign(..., producer_model=)`).
4. Hermes/SKILL: 지시 채팅 표는 `result.json`의 `fit.axes` / `design.nodes`를 그대로 찍는다. 산문 꾸미기 금지.
5. `/progress` 유지. Claude 위젯 픽셀 복제·유출 소스 금지.
6. 해당 unittest + `bash tests/run.sh`. 설치본 rsync.

## 하지 말 것

- OS / E2 / Control Tower / 파일럿 재개
- 여행 Y/M/P 노드 하드코딩
- git push, 히스토리 rewrite
- 실원장·실명·실금액
- 거절된 설계 그대로 구현
- “닫았다/완료” 선언 (구멍 6개 + 테스트 전까지)

## 보고

끝나면: 고친 설계 경로, 테스트 명령과 exit, 파일 SHA, 아직 아닌 것을 정직하게.

존댓말 불필요. 코드와 증거만.
