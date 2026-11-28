#!/usr/bin/env bash
# Run with bash; installation is performed only when this script is started.
set -Eeuo pipefail

PROJECT_ROOT="/data/lz/pythonProjects/RS_Agent_MVP"
RS_AGENT_PYTHON="${RS_AGENT_PYTHON:-/data/wgq/anaconda3/envs/rs_agent/bin/python}"
WHEEL_DIR="${PROJECT_ROOT}/.cache/cu124-wheels"
# Ignore global/site pip configuration as well as user and environment options.
export PIP_CONFIG_FILE=/dev/null

trap 'install_status=$?; printf "\nINSTALL_EXIT_CODE=%s\n" "$install_status"' EXIT

if [[ ! -x "$RS_AGENT_PYTHON" ]]; then
    printf 'Python interpreter does not exist: %s\n' "$RS_AGENT_PYTHON" >&2
    exit 1
fi

"$RS_AGENT_PYTHON" - <<'PY'
import sys
print("Target interpreter:", sys.executable, flush=True)
print("Python:", sys.version.split()[0], flush=True)
if sys.version_info[:2] != (3, 10):
    raise SystemExit("This installation recipe expects Python 3.10.")
PY

mkdir -p "$WHEEL_DIR"
cd "$PROJECT_ROOT"

PIP_NETWORK_ARGS=(--timeout 300 --retries 10 --resume-retries 20 --progress-bar off)
TORCH_PACKAGES=("torch==2.6.0+cu124" "torchvision==0.21.0+cu124" "torchaudio==2.6.0+cu124")

printf '\nDownloading the three CUDA 12.4 wheels from the PyTorch index.\n'
# --no-deps applies only to downloading these three wheels. Dependencies are
# resolved and installed normally in the following pip install invocation.
# --isolated and PIP_CONFIG_FILE prevent inherited extra indexes from
# reintroducing the failing URL.
"$RS_AGENT_PYTHON" -u -m pip --isolated download \
    --no-deps \
    --dest "$WHEEL_DIR" \
    --index-url https://download.pytorch.org/whl/cu124 \
    "${PIP_NETWORK_ARGS[@]}" \
    "${TORCH_PACKAGES[@]}"

printf '\nInstalling the local CUDA wheels and resolving dependencies from PyPI.\n'
"$RS_AGENT_PYTHON" -u -m pip --isolated install \
    --index-url https://pypi.org/simple \
    --find-links "$WHEEL_DIR" \
    "${PIP_NETWORK_ARGS[@]}" \
    "${TORCH_PACKAGES[@]}" \
    "vllm==0.8.5.post1" \
    "transformers==4.51.3" \
    "openai>=1.52,<2"

printf '\nChecking package requirements.\n'
"$RS_AGENT_PYTHON" -m pip check

"$RS_AGENT_PYTHON" - <<'PY'
from importlib.metadata import version

expected = {
    "torch": "2.6.0+cu124",
    "torchvision": "0.21.0+cu124",
    "torchaudio": "2.6.0+cu124",
    "vllm": "0.8.5.post1",
    "transformers": "4.51.3",
}
for name, wanted in expected.items():
    installed = version(name)
    print(f"{name}: {installed}", flush=True)
    if installed != wanted:
        raise SystemExit(f"Version mismatch for {name}: expected {wanted}")
print("openai:", version("openai"), flush=True)
print("DEPENDENCY_INSTALLATION=PASS", flush=True)
print("GPU visibility and model startup still require separate validation.", flush=True)
PY
