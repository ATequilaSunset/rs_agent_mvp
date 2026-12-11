"""Freeze a new KB version once; never overwrite a frozen version."""
from pathlib import Path
import datetime,hashlib,json,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
from validate import validate
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
m=json.loads((HERE/'manifest.json').read_text());assert not m.get('frozen'),'Version already frozen'
validate(write_report=True)
files=[p for p in sorted(HERE.rglob('*')) if p.is_file() and p.name not in ['manifest.json','checksums.sha256'] and '__pycache__' not in p.parts]
m['artifact_sha256']={str(p.relative_to(HERE)):sha(p) for p in files};m['frozen']=True;m['frozen_at_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();m['post_freeze_validation_command']='python validate.py';m['source_registry_sha256']=sha(HERE/'sources.jsonl');m['pre_freeze_validation_report_sha256']=sha(HERE/'validation_report.json')
(HERE/'manifest.json').write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n')
(HERE/'checksums.sha256').write_text(''.join(f'{sha(p)}  {p.relative_to(HERE)}\n' for p in files+[HERE/'manifest.json']))
r=validate();print(json.dumps({'passed':r['passed'],'frozen_integrity':r['frozen_integrity'],'kb_version':m['kb_version'],'entries_sha256':m['entries_sha256'],'source_registry_sha256':m['source_registry_sha256'],'manifest_sha256':sha(HERE/'manifest.json')},ensure_ascii=False,indent=2))
