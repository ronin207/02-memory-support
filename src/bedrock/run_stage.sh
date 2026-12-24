#!/usr/bin/env bash
# One full Mem0 screening pass (80 events) per model, strictly one model after another.
# Usage: bash src/bedrock/run_stage.sh <repeat-index>
# Per-model spending stops sum to under $10. Prices are USD per million tokens (AWS price list, us-east-2, 2026-12-09).
set -u
REPEAT="${1:?repeat index}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$ROOT/src/envs/mem0-bedrock/bin/python"
LOG="$ROOT/src/bedrock/results/stage-r${REPEAT}.log"
mkdir -p "$ROOT/src/bedrock/results"
#        model id                               in    out   stop
MODELS=(
  "google.gemma-3-4b-it                    0.04  0.08  0.20"
  "google.gemma-3-12b-it                   0.09  0.29  0.30"
  "google.gemma-3-27b-it                   0.23  0.38  0.60"
  "mistral.ministral-3-8b-instruct         0.15  0.15  0.40"
  "mistral.mistral-large-3-675b-instruct   0.50  1.50  1.20"
  "qwen.qwen3-32b-v1:0                     0.15  0.60  0.50"
  "qwen.qwen3-235b-a22b-2507-v1:0          0.22  0.88  0.60"
  "openai.gpt-oss-20b-1:0                  0.07  0.30  0.30"
  "openai.gpt-oss-120b-1:0                 0.15  0.60  0.50"
  "deepseek.v3.2                           0.62  1.85  1.50"
  "moonshotai.kimi-k2.5                    0.60  3.00  1.60"
  "zai.glm-5                               1.00  3.20  2.20"
)
for row in "${MODELS[@]}"; do
  read -r model pin pout stop <<<"$row"
  echo "=== $(date -u +%FT%TZ) START $model r$REPEAT (stop \$$stop)" | tee -a "$LOG"
  BEDROCK_MODEL="$model" PRICE_IN="$pin" PRICE_OUT="$pout" MAX_USD="$stop" REPEAT="$REPEAT" \
    "$PY" "$ROOT/src/bedrock/run_mem0_screening_bedrock.py" 2>&1 \
    | grep -E '^\[|TOTALS|wrote|Traceback|Error' | tee -a "$LOG" | tail -3
done
echo "=== $(date -u +%FT%TZ) STAGE r$REPEAT DONE" | tee -a "$LOG"
