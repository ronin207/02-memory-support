#!/usr/bin/env bash
# One full screening pass (40 cases x 2 revocations, A first) per model for Graphiti or Cognee,
# strictly one model after another.
# Usage: bash src/bedrock/run_stage_system.sh <graphiti|cognee> <repeat-index> [first-N-models]
# Per-model spending stops are about twice the estimate from the one-case smoke tests of 2026-12-09
# (Graphiti about 10.3k in / 1.6k out tokens per event, Cognee about 5.9k in / 2.8k out) and sum to
# $10.70 (Graphiti) and $9.90 (Cognee). Prices are USD per million tokens (AWS price list, us-east-2, 2026-12-09).
# DRY=1 prints the commands without running them.
set -u
SYSTEM="${1:?graphiti or cognee}"
REPEAT="${2:?repeat index}"
FIRST="${3:-99}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
case "$SYSTEM" in
  graphiti) PY="$ROOT/src/envs/graphiti/bin/python"; SCRIPT="run_graphiti_screening_bedrock.py"; PREFIX="" ;;
  cognee)   PY="$ROOT/src/envs/cognee/bin/python";   SCRIPT="run_cognee_screening_bedrock.py";   PREFIX="bedrock/converse/" ;;
  *) echo "unknown system: $SYSTEM" >&2; exit 2 ;;
esac
LOG="$ROOT/src/bedrock/results/stage-${SYSTEM}-r${REPEAT}.log"
mkdir -p "$ROOT/src/bedrock/results"
#        model id                               in    out   stop(graphiti) stop(cognee)
MODELS=(
  "google.gemma-3-4b-it                    0.04  0.08  0.20  0.20"
  "google.gemma-3-12b-it                   0.09  0.29  0.25  0.25"
  "google.gemma-3-27b-it                   0.23  0.38  0.50  0.40"
  "mistral.ministral-3-8b-instruct         0.15  0.15  0.30  0.25"
  "mistral.mistral-large-3-675b-instruct   0.50  1.50  1.25  1.15"
  "qwen.qwen3-32b-v1:0                     0.15  0.60  0.40  0.40"
  "qwen.qwen3-235b-a22b-2507-v1:0          0.22  0.88  0.60  0.60"
  "openai.gpt-oss-20b-1:0                  0.07  0.30  0.60  0.40"
  "openai.gpt-oss-120b-1:0                 0.15  0.60  0.80  0.60"
  "deepseek.v3.2                           0.62  1.85  1.50  1.40"
  "moonshotai.kimi-k2.5                    0.60  3.00  1.80  1.90"
  "zai.glm-5                               1.00  3.20  2.50  2.35"
)
n=0
for row in "${MODELS[@]}"; do
  n=$((n + 1)); [ "$n" -gt "$FIRST" ] && break
  [ "$n" -le "${SKIP:-0}" ] && continue   # SKIP=<k> leaves out the first k models
  read -r model pin pout stop_g stop_c <<<"$row"
  stop="$stop_g"; [ "$SYSTEM" = cognee ] && stop="$stop_c"
  if [ "${DRY:-0}" = 1 ]; then
    echo "BEDROCK_MODEL=${PREFIX}${model} PRICE_IN=$pin PRICE_OUT=$pout MAX_USD=$stop REPEAT=$REPEAT $PY src/bedrock/$SCRIPT"
    continue
  fi
  echo "=== $(date -u +%FT%TZ) START $SYSTEM $model r$REPEAT (stop \$$stop)" | tee -a "$LOG"
  BEDROCK_MODEL="${PREFIX}${model}" PRICE_IN="$pin" PRICE_OUT="$pout" MAX_USD="$stop" REPEAT="$REPEAT" \
    "$PY" "$ROOT/src/bedrock/$SCRIPT" 2>&1 \
    | grep -E '^\[|TOTALS|wrote|Traceback' | tee -a "$LOG" | tail -3
done
[ "${DRY:-0}" = 1 ] || echo "=== $(date -u +%FT%TZ) STAGE $SYSTEM r$REPEAT DONE" | tee -a "$LOG"
