#!/usr/bin/env bash
# gemini CLI 자식 계약(-p <prompt> -y [--model <id>])을 Antigravity CLI(agy)로 번역하는 심.
#
# 왜: 2026-08 구글이 gemini-cli 개인 무료(Code Assist) 티어를 Antigravity로 이관해
# OAuth 무료 루트가 닫혔다(IneligibleTierError). agy는 같은 구글 계정으로 Gemini 모델을
# 서빙하므로, codex_runner.mjs에 `--gemini-bin <이 파일>`을 주면 gemini 벤더 자식이 agy로 돈다.
#
# 모델 매핑: 러너의 gemini-* 모델 id → agy 표시명. 미지의 id는 기본값으로 보내되
# stderr에 치환 사실을 남긴다(침묵 치환 금지). agy 호출 형태는 _shared/backends.json의
# 검증된 gemini 워커 args_template(--mode plan --sandbox --print-timeout)을 따른다.
set -uo pipefail

AGY_BIN="${GRAPH_RUN_AGY_BIN:-agy}"
DEFAULT_AGY_MODEL="${GRAPH_RUN_AGY_DEFAULT_MODEL:-Gemini 3.7 Flash (High)}"

prompt=""
have_prompt=0
model_id=""
while [ $# -gt 0 ]; do
  case "$1" in
    -p|--prompt)
      prompt="${2-}"; have_prompt=1; shift 2 ;;
    --model)
      model_id="${2-}"; shift 2 ;;
    -y|--yolo)
      shift ;;
    *)
      # gemini CLI 전용 옵션은 agy에 대응물이 없으면 조용히 무시하지 않고 기록만 한다.
      echo "agy_gemini_shim: ignoring gemini-cli arg: $1" >&2
      shift ;;
  esac
done

if [ "$have_prompt" -ne 1 ] || [ -z "$prompt" ]; then
  echo "agy_gemini_shim: error: no prompt (-p) given" >&2
  exit 2
fi

# agy 로스터(2026-08-27 `agy models` 실측): Flash 3.5/3.6/3.7, Pro 3.1.
# 중립 벤치(Artificial Analysis) 실측: 3.7 Flash(high) 56 > 3.1 Pro 48 — 신형 Flash가 구형 Pro보다 강하다.
# 따라서 pro id 요청도 기본은 3.7 Flash(High). 심층추론 칸에 3.1 Pro가 필요하면
# GRAPH_RUN_AGY_PRO_MODEL="Gemini 3.1 Pro (High)" 로 지정한다.
PRO_AGY_MODEL="${GRAPH_RUN_AGY_PRO_MODEL:-$DEFAULT_AGY_MODEL}"
case "$model_id" in
  ""|gemini-*-flash|gemini-*-flash-*|gemini-3.7-flash*)
    agy_model="$DEFAULT_AGY_MODEL" ;;
  gemini-*-pro|gemini-*-pro-*)
    agy_model="$PRO_AGY_MODEL" ;;
  *)
    agy_model="$DEFAULT_AGY_MODEL"
    echo "agy_gemini_shim: no agy mapping for ${model_id}; substituting '${DEFAULT_AGY_MODEL}'" >&2 ;;
esac

exec "$AGY_BIN" \
  --model "$agy_model" \
  --mode plan \
  --sandbox \
  --print-timeout 10m \
  --prompt "$prompt"
