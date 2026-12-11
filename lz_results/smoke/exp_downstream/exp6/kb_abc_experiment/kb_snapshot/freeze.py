"""Freeze only after validation. Existing frozen versions are never rewritten."""
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    path=HERE/'manifest.json'
    manifest=json.loads(path.read_text(encoding='utf-8'))
    if manifest.get('frozen'):
        raise FileExistsError('Already frozen; use validate.py to verify or create a new version')
    spec=importlib.util.spec_from_file_location('kb_validation_for_freeze',HERE/'validate.py')
    validator=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(validator)
    report,selfchecks=validator.validate(write_report=True)
    assert report['passed'] and selfchecks['passed']
    required={'README.md','entries.jsonl','sources.jsonl','conflicts.jsonl','coverage_gaps.md',
        'experiment_plan.md','retrieval_config.json','retrieve.py','selfcheck_cases.jsonl',
        'selfcheck_results.json','validation_report.json','build_access_log.json'}
    assert all((HERE/name).is_file() for name in required)
    files={str(p.relative_to(HERE)):sha(p) for p in sorted(HERE.rglob('*')) if p.is_file() and p.name not in {'manifest.json','checksums.sha256'}}
    manifest.update(frozen=True,frozen_at_utc=datetime.now(timezone.utc).isoformat(),
        freeze_policy='Never overwrite this version; edits require a new version directory',
        artifact_sha256=files,validation_report_sha256=sha(HERE/'validation_report.json'),
        selfcheck_results_sha256=sha(HERE/'selfcheck_results.json'))
    path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    checksum_files={str(p.relative_to(HERE)):sha(p) for p in sorted(HERE.rglob('*')) if p.is_file() and p.name!='checksums.sha256'}
    (HERE/'checksums.sha256').write_text(''.join(f'{value}  {name}\n' for name,value in checksum_files.items()),encoding='utf-8')
    final,_=validator.validate(write_report=False)
    assert final['frozen_integrity']['verified']
    print(json.dumps({'frozen':True,'kb_version':manifest['kb_version'],'entries':manifest['entry_count'],
        'files_verified':final['frozen_integrity']['file_count'],'entries_sha256':manifest['entries_sha256']},ensure_ascii=False))


if __name__=='__main__':
    main()
