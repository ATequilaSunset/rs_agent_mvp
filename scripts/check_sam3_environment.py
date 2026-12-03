"""Check the native SAM3 import chain and NumPy bridges without loading a model."""
from __future__ import annotations

import argparse
from importlib import metadata
import json
from pathlib import Path
import subprocess
import sys


PROTECTED = ('torch', 'torchvision', 'torchaudio', 'vllm', 'transformers', 'numpy', 'openai')
DEPENDENCIES = ('timm', 'ftfy', 'iopath', 'portalocker', 'wcwidth', 'decord', 'pycocotools')


def check(source):
    import numpy as np
    import torch
    import sam3
    from sam3.model_builder import build_sam3_image_model
    from sam3.model.sam3_image_processor import Sam3Processor
    import timm
    import ftfy
    from iopath.common.file_io import g_pathmgr
    import portalocker
    import wcwidth
    import decord
    from pycocotools import mask as mask_utils
    import vllm
    import transformers
    from transformers import AutoTokenizer

    source = Path(source).resolve(strict=True)
    actual = Path(sam3.__file__).resolve()
    if actual != source / 'sam3' / '__init__.py':
        raise RuntimeError('SAM3 was not imported from the configured source: ' + str(actual))
    if Path(sys.prefix).name != 'rs_agent':
        raise RuntimeError('Check must run in rs_agent')

    # Exercise compiled NumPy/torch and mask-extension boundaries, not just find_spec.
    expected = np.zeros((9, 13), dtype=np.uint8)
    expected[2:7, 3:10] = 1
    expected[4, 6] = 0
    restored = torch.from_numpy(expected).clone().numpy()
    np.testing.assert_array_equal(restored, expected)
    encoded = mask_utils.encode(np.asfortranarray(expected))
    np.testing.assert_array_equal(mask_utils.decode(encoded), expected)
    assert int(mask_utils.area(encoded)) == 34
    frame = np.zeros((3, 4, 3), dtype=np.uint8)
    np.testing.assert_array_equal(decord.ndarray.array(frame).asnumpy(), frame)
    tokenizer = AutoTokenizer.from_pretrained('/data/lz/models/Qwen3-32B', local_files_only=True)
    tokens = tokenizer.apply_chat_template([{'role': 'user', 'content': 'SAM3 import compatibility check'}],
                                          tokenize=True, add_generation_prompt=True, enable_thinking=False)
    if not tokens:
        raise RuntimeError('Existing Qwen tokenizer produced no tokens')

    pip_check = subprocess.run([sys.executable, '-m', 'pip', 'check'], capture_output=True, text=True, timeout=60)
    return {'passed': pip_check.returncode == 0, 'python': sys.executable, 'prefix': sys.prefix, 'sam3_source': str(actual),
            'sam3_version': sam3.__version__,
            'versions': {name: metadata.version(name) for name in PROTECTED + DEPENDENCIES},
            'checks': {'native_model_builder_import': callable(build_sam3_image_model),
                       'native_processor_import': callable(Sam3Processor), 'torch_numpy_round_trip': True,
                       'pycocotools_numpy_round_trip': True, 'decord_numpy_round_trip': True,
                       'existing_vllm_import': True, 'existing_qwen_tokenizer': True},
            'pip_check': {'exit_code': pip_check.returncode, 'output': pip_check.stdout + pip_check.stderr},
            'model_loaded': False, 'gpu_inference_executed': False,
            'source_registration': 'rs_agent_sam3_source.pth; no sam3 distribution metadata installed',
            'upstream_numpy_requirement': 'SAM3 declares numpy==1.26; existing numpy is retained and tested here'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', default='/data/lz/pythonProjects/sam3')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = check(args.source)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
