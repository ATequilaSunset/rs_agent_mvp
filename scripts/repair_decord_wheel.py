"""Correct decord 0.6.0's WHEEL tag to match its published py3-none filename.

The upstream archive embeds a cp36-cp36m tag despite loading libdecord through
ctypes, rather than a CPython extension. Only WHEEL/RECORD metadata is changed;
every package-code and native-library payload is compared byte for byte.
"""
from __future__ import annotations

import hashlib
import base64
import csv
import copy
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import zipfile

from wheel.wheelfile import WheelFile


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(source, ready):
    source, ready = Path(source).resolve(), Path(ready).resolve()
    ready.mkdir(parents=True, exist_ok=True)
    filename = 'decord-0.6.0-py3-none-manylinux2010_x86_64.whl'
    original = source / filename
    old_tag = b'Tag: cp36-cp36m-manylinux2010_x86_64'
    new_tag = b'Tag: py3-none-manylinux2010_x86_64'
    for path in source.glob('*.whl'):
        if path.name != filename:
            shutil.copyfile(path, ready / path.name)

    with zipfile.ZipFile(original) as wheel:
        metadata_name = next(n for n in wheel.namelist() if n.endswith('.dist-info/WHEEL'))
        metadata = wheel.read(metadata_name)
        if old_tag not in metadata and new_tag not in metadata:
            raise RuntimeError('Unexpected decord metadata; refusing to retag')
        native = [n for n in wheel.namelist() if n.endswith(('.so', '.pyd', '.dll'))]
        if native != ['decord/libdecord.so'] or b'ctypes.CDLL' not in wheel.read('decord/_ffi/base.py'):
            raise RuntimeError('Unexpected decord native interface; refusing to retag')
        if wheel.testzip() is not None:
            raise RuntimeError('Upstream wheel failed ZIP integrity checks')
        record_name = metadata_name.replace('/WHEEL', '/RECORD')
        record_mismatches = []
        for name, recorded_hash, _ in csv.reader(io.StringIO(wheel.read(record_name).decode())):
            if not recorded_hash:
                continue
            algorithm, expected = recorded_hash.split('=', 1)
            actual = base64.urlsafe_b64encode(hashlib.new(algorithm, wheel.read(name)).digest()).rstrip(b'=').decode()
            if actual != expected:
                # The published wheel also has a stale hash for this non-code
                # metadata file. Rebuilding RECORD fixes it without changing it.
                if name != metadata_name.replace('/WHEEL', '/top_level.txt') or wheel.read(name) != b'decord\n':
                    raise RuntimeError('Unexpected upstream payload hash mismatch: ' + name)
                record_mismatches.append(name)
        with tempfile.TemporaryDirectory(dir=ready) as temporary:
            candidate = Path(temporary) / filename
            with WheelFile(candidate, 'w') as fixed:
                for info in wheel.infolist():
                    if info.filename.endswith(('/RECORD', '/RECORD.jws', '/RECORD.p7s')):
                        continue
                    payload = wheel.read(info.filename)
                    if info.filename == metadata_name:
                        payload = payload.replace(old_tag, new_tag)
                    fixed.writestr(copy.copy(info), payload)
            with WheelFile(candidate) as fixed:
                changed = [name for name in wheel.namelist()
                           if wheel.read(name) != fixed.read(name)]
                if set(changed) - {metadata_name, metadata_name.replace('/WHEEL', '/RECORD')}:
                    raise RuntimeError('Repair altered a package payload; refusing output')
            candidate.replace(ready / filename)

    report = {'package': 'decord==0.6.0', 'upstream_wheel': str(original),
              'upstream_sha256': digest(original), 'repaired_wheel': str(ready / filename),
              'repaired_sha256': digest(ready / filename), 'changed_entries': changed,
              'upstream_stale_record_entries': record_mismatches,
              'code_and_native_payloads_unchanged': True,
              'tag': 'py3-none-manylinux2010_x86_64',
              'reason': 'Match internal metadata to the upstream py3-none wheel filename and ctypes interface'}
    (ready / 'decord_repair.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    prepare(*sys.argv[1:])
