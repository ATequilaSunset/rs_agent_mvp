#!/usr/bin/env bash
set -Eeuo pipefail
RS_AGENT_PYTHON="${RS_AGENT_PYTHON:-/data/wgq/anaconda3/envs/rs_agent/bin/python}"
export PYTHONPATH="/data/lz/pythonProjects/RS_Agent_MVP/src${PYTHONPATH:+:$PYTHONPATH}"
export CUDA_VISIBLE_DEVICES=""
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
exec "$RS_AGENT_PYTHON" -u -m rs_agent.graph_qa "$@"
