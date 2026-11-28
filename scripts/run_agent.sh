#!/usr/bin/env bash
set -Eeuo pipefail
RS_AGENT_PYTHON="${RS_AGENT_PYTHON:-/data/wgq/anaconda3/envs/rs_agent/bin/python}"
export PYTHONPATH="/data/lz/pythonProjects/RS_Agent_MVP/src${PYTHONPATH:+:$PYTHONPATH}"
export CUDA_VISIBLE_DEVICES="${CUDA_VISIBLE_DEVICES:-3}"
export YOLO_CONFIG_DIR=/data/lz/pythonProjects/RS_Agent_MVP/.cache/ultralytics
export MPLCONFIGDIR=/data/lz/pythonProjects/RS_Agent_MVP/.cache/matplotlib
export MPLBACKEND=Agg
exec "$RS_AGENT_PYTHON" -u -m rs_agent.cli "$@"
