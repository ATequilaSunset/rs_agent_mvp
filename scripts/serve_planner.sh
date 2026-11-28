#!/usr/bin/env bash
set -Eeuo pipefail

RS_AGENT_PYTHON="${RS_AGENT_PYTHON:-/data/wgq/anaconda3/envs/rs_agent/bin/python}"
PLANNER_MODEL_PATH="${PLANNER_MODEL_PATH:-/data/lz/models/Qwen3-32B}"
PLANNER_PORT="${PLANNER_PORT:-18000}"
PLANNER_MAX_MODEL_LEN="${PLANNER_MAX_MODEL_LEN:-8192}"
PLANNER_GPU_MEMORY_UTILIZATION="${PLANNER_GPU_MEMORY_UTILIZATION:-0.90}"
PLANNER_REASONING_PARSER="${PLANNER_REASONING_PARSER:-}"
RS_AGENT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PYTHONPATH="$RS_AGENT_ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
export CUDA_VISIBLE_DEVICES="${CUDA_VISIBLE_DEVICES:-0,1}"
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export VLLM_WORKER_MULTIPROC_METHOD=spawn

if [[ ! -x "$RS_AGENT_PYTHON" || ! -f "$PLANNER_MODEL_PATH/config.json" ]]; then
    printf 'Missing interpreter or local model configuration.\n' >&2
    exit 1
fi

printf 'Starting Qwen planner: GPUs=%s, port=%s, model=%s\n' \
    "$CUDA_VISIBLE_DEVICES" "$PLANNER_PORT" "$PLANNER_MODEL_PATH"
reasoning_args=()
if [[ -n "$PLANNER_REASONING_PARSER" ]]; then
    reasoning_args=(--enable-reasoning --reasoning-parser "$PLANNER_REASONING_PARSER"
        --middleware rs_agent.vllm_compat.honor_thinking_mode)
fi
exec "$RS_AGENT_PYTHON" -u -m vllm.entrypoints.openai.api_server \
    --model "$PLANNER_MODEL_PATH" \
    --served-model-name qwen3-32b \
    --host 127.0.0.1 \
    --port "$PLANNER_PORT" \
    --dtype bfloat16 \
    --tensor-parallel-size 2 \
    --max-model-len "$PLANNER_MAX_MODEL_LEN" \
    --max-num-seqs 1 \
    --gpu-memory-utilization "$PLANNER_GPU_MEMORY_UTILIZATION" \
    --enforce-eager \
    --disable-log-requests \
    "${reasoning_args[@]}"
