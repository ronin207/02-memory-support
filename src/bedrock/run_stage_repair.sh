#!/usr/bin/env bash
# One full Mem0 repair pass (40 cases x 2 arms: no repair, support-ledger repair) per model, strictly one model after another.
# Usage: bash src/bedrock/run_stage_repair.sh <repeat-index>
# Per-model spending stops sum to under $12. Prices are USD per million tokens (AWS price list, us-east-2, 2026-12-09).
set -u
REPEAT="${1:?repeat index}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$ROOT/src/envs/mem0-bedrock/bin/python"
LOG="$ROOT/src/bedrock/results/stage-repair-r${REPEAT}.log"
mkdir -p "$ROOT/src/bedrock/results"
#        model id                               in    out   stop
MODELS=(
  "google.gemma-3-4b-it                    0.04  0.08  0.24"
  "google.gemma-3-12b-it                   0.09  0.29  0.36"
  "google.gemma-3-27b-it                   0.23  0.38  0.72"
  "mistral.ministral-3-8b-instruct         0.15  0.15  0.48"
  "mistral.mistral-large-3-675b-instruct   0.50  1.50  1.44"
  "qwen.qwen3-32b-v1:0                     0.15  0.60  0.60"
  "qwen.qwen3-235b-a22b-2507-v1:0          0.22  0.88  0.72"
  "openai.gpt-oss-20b-1:0                  0.07  0.30  0.36"
  "openai.gpt-oss-120b-1:0                 0.15  0.60  0.60"
  "deepseek.v3.2                           0.62  1.85  1.80"
  "moonshotai.kimi-k2.5                    0.60  3.00  1.92"
  "zai.glm-5                               1.00  3.20  2.64"
)
for row in "${MODELS[@]}"; do
  read -r model pin pout stop <<<"$row"
  echo "=== $(date -u +%FT%TZ) START $model r$REPEAT (stop \$$stop)" | tee -a "$LOG"
  BEDROCK_MODEL="$model" PRICE_IN="$pin" PRICE_OUT="$pout" MAX_USD="$stop" REPEAT="$REPEAT" \
    "$PY" "$ROOT/src/bedrock/run_mem0_repair_bedrock.py" 2>&1 \
    | grep -E '^\[|SUMMARY|TOTALS|wrote|Traceback|Error' | tee -a "$LOG" | tail -3
done
echo "=== $(date -u +%FT%TZ) STAGE r$REPEAT DONE" | tee -a "$LOG"
