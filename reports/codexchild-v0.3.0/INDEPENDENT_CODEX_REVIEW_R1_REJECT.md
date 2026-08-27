검토 스냅샷: HEAD `178e4c7c…`, dirty diff SHA-256 `d30f63cf…`.

## Findings

- **High — requested/observed 판정이 축별 정직성을 깨뜨립니다.** [codex_runner.mjs](/Users/gimsuyeong/Developer/graph-run-worktrees/codex-native-runtime-20260824/plugins/graph-run/skills/graph-run/scripts/codex_runner.mjs:464)는 요청·관측 필드의 *개수*만 비교합니다. 예를 들어 model만 요청했는데 effort만 관측되어도 `1 >= 1`이라 `observed`가 됩니다. 반대 경우도 같습니다. 이 잘못된 상태가 node record, events, Live View에 전파됩니다. model/effort를 각각 대조하고 비대칭 관측 회귀 테스트가 필요합니다.

- **Medium — smoke 증거가 현재 runner 소스와 완전히 결속되지 않습니다.** [run metadata](/Users/gimsuyeong/Developer/graph-run-worktrees/codex-native-runtime-20260824/plugins/graph-run/skills/graph-run/scripts/codex_runner.mjs:852)는 workflow/model-plan SHA는 기록하지만 runner SHA/version은 기록하지 않습니다. smoke 폴더에는 구형 2회와 최신 2회가 함께 있고 authoritative/superseded manifest도 없습니다. 최신 실제 provider/resume 실행은 유효하지만, 현재 runner 및 부모 stdout/stderr 채널 호환성까지 독립적으로 증명하지는 못합니다.

- **Low — 문서가 router 판단을 일부 복제합니다.** [README.md](/Users/gimsuyeong/Developer/graph-run-worktrees/codex-native-runtime-20260824/README.md:120)의 Luna/기계·Terra/구현·Sol/고위험 매핑은 실행 heuristic은 아니지만 외부 router와 함께 변해야 하는 drift-prone 사본입니다.

## Acceptance matrix

| 항목 | 판정 | 근거 |
|---|---|---|
| External-router immutable plan | PASS | 실제 router 경로와 SHA 일치, atomic compile, run-local plan SHA |
| 중복 routing heuristic 없음 | PARTIAL | 실행 코드는 router만 호출하지만 README에 매핑 반복 |
| Child model/effort argv | PASS | 실제 smoke command에 `--model`과 effort `-c` 확인 |
| Model/effort-aware resume | PASS | 최신 base `miss=1`, resume `hit=1`; signature에 plan/model/effort 포함 |
| stderr-only safe Live View | PASS/PARTIAL | prompt/output 제외 구현은 확인, 실제 부모 stderr 캡처는 없음 |
| Append-only `events.jsonl` | PASS | append 구현, 최신 smoke sequence 1..N 및 schema 정상 |
| Atomic `live-status.json` | PASS | 같은 디렉터리 임시 파일 후 rename, 잔여 temp 없음 |
| Requested vs observed honesty | **FAIL** | 비대칭 요청/관측 시 `observation_status` 오판 |
| Parent stdout compatibility | PASS/PARTIAL | 코드상 최종 JSON 한 줄 유지, 실제 부모 stdout 증거 없음 |
| Node `vm` trust boundary | PASS | 보안 sandbox가 아니라 승인된 로컬 스크립트 경계라고 정직하게 문서화 |
| Tests | PARTIAL | syntax·diff check와 비-temp 테스트 10개 통과; 전체 suite는 평가 환경의 writable temp 부재로 실행 불가 |
| Real provider/resume smoke | PASS/PARTIAL | 최신 두 run 성공 및 정확한 cache hit; source/channel 결속은 불완전 |

최신 smoke는 실제 provider run과 resume를 증명했고 `model_observed=null`, `requested_not_verified`로 과장하지 않았습니다. 민감정보 원문은 열람·출력하지 않았으며 제한적 credential-shape 파일 검사에서는 후보가 없었습니다.

VERDICT: REJECT

