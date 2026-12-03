#!/usr/bin/env bash
set -Eeuo pipefail

RS_AGENT_PYTHON="${RS_AGENT_PYTHON:-/data/wgq/anaconda3/envs/rs_agent/bin/python}"
RS_SAM3_SOURCE="${RS_SAM3_SOURCE:-/data/lz/pythonProjects/sam3}"
RS_SAM3_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RS_SAM3_WHEELS="${RS_SAM3_WHEELS:-$RS_SAM3_ROOT/.cache/sam3-wheels}"
RS_SAM3_READY_WHEELS="$RS_SAM3_ROOT/.cache/sam3-ready-wheels"
export PIP_CACHE_DIR="$RS_SAM3_ROOT/.cache/pip"
export PIP_DISABLE_PIP_VERSION_CHECK=1
export PYTHONDONTWRITEBYTECODE=1

# Validate the target and path registration before modifying the environment.
"$RS_AGENT_PYTHON" - "$RS_SAM3_SOURCE" <<'PY'
from pathlib import Path
import sys
import sysconfig

source = Path(sys.argv[1]).resolve(strict=True)
if Path(sys.prefix).name != 'rs_agent':
    raise SystemExit('Refuse to install outside the rs_agent environment: ' + sys.prefix)
if not (source / 'sam3' / 'model_builder.py').is_file():
    raise SystemExit('Missing native SAM3 source: ' + str(source))
pth = Path(sysconfig.get_path('purelib')) / 'rs_agent_sam3_source.pth'
if pth.exists() and pth.read_text() != str(source) + '\n':
    raise SystemExit('Refuse to overwrite a different source registration: ' + str(pth))
print('Target Python:', sys.executable)
print('Local SAM3 source:', source)
PY

# Build/download into the workspace first; this does not change installed packages.
mkdir -p "$RS_SAM3_WHEELS"
"$RS_AGENT_PYTHON" -m pip wheel --no-deps --no-build-isolation \
    --requirement "$RS_SAM3_ROOT/requirements-sam3.txt" \
    --wheel-dir "$RS_SAM3_WHEELS"

"$RS_AGENT_PYTHON" "$RS_SAM3_ROOT/scripts/repair_decord_wheel.py" "$RS_SAM3_WHEELS" "$RS_SAM3_READY_WHEELS"

"$RS_AGENT_PYTHON" - "$RS_SAM3_ROOT" "$RS_SAM3_SOURCE" "$RS_SAM3_READY_WHEELS" <<'PY'
from importlib import metadata
from pathlib import Path
import subprocess
import sys
import sysconfig

root, source, wheels = map(Path, sys.argv[1:])
protected = ('torch', 'torchvision', 'torchaudio', 'vllm', 'transformers', 'numpy', 'openai')
before = {name: metadata.version(name) for name in protected}
subprocess.run([sys.executable, '-m', 'pip', 'install', '--no-index', '--no-deps',
                '--find-links', str(wheels), '--requirement', str(root / 'requirements-sam3.txt')], check=True)
if 'Tag: cp36-cp36m-' in metadata.distribution('decord').read_text('WHEEL'):
    subprocess.run([sys.executable, '-m', 'pip', 'install', '--no-index', '--no-deps', '--force-reinstall',
                    str(wheels / 'decord-0.6.0-py3-none-manylinux2010_x86_64.whl')], check=True)
after = {name: metadata.version(name) for name in protected}
if before != after:
    raise SystemExit('Protected package versions changed: ' + repr((before, after)))
pth = Path(sysconfig.get_path('purelib')) / 'rs_agent_sam3_source.pth'
pth.write_text(str(source.resolve()) + '\n')
print('Registered source:', pth)
print('Protected versions:', after)
PY
