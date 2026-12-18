"""Install the validated directory, retaining the complete original as backup."""
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
from zoneinfo import ZoneInfo

from prepare import WORK,SOURCE,STAGE,BACKUP,inventory,read,save,validate


def main():
    pending=SOURCE.with_name('.RGB_non_disaster_vis_alignment_pending_20261212_202634')
    assert not pending.exists() and not BACKUP.exists()
    original=read(WORK/'original_files_sha256.json')
    prepared=read(WORK/'prepared_files_sha256.json')
    assert inventory(SOURCE)==original,'Source changed after staging; do not apply stale cleanup'
    assert inventory(STAGE)==prepared,'Prepared directory changed after validation'
    ids=set(read(STAGE/'ThinkGeoBench.json'))
    shutil.copytree(STAGE,pending,copy_function=shutil.copy2)
    assert inventory(pending)==prepared
    validate(pending,ids)
    assert inventory(SOURCE)==original,'Source changed during copy; stop before rename'
    os.rename(SOURCE,BACKUP)
    try:
        os.rename(pending,SOURCE)
    except BaseException:
        os.rename(BACKUP,SOURCE)
        raise
    try:
        assert inventory(SOURCE)==prepared
        assert inventory(BACKUP)==original
        result=validate(SOURCE,ids)
    except BaseException:
        # Preserve the failed new version as well as restoring the original.
        failed=SOURCE.with_name('.RGB_non_disaster_vis_alignment_failed_20261212_202634')
        os.rename(SOURCE,failed)
        os.rename(BACKUP,SOURCE)
        raise
    report={'applied_at':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),'status':'completed',
            'directory':str(SOURCE),'complete_original_backup':str(BACKUP),
            'validation':result,'original_backup_byte_integrity':True,
            'prepared_install_byte_integrity':True,'original_vis_bytes_preserved':True,
            'removed_question_ids':read(WORK/'preparation_report.json')['removed_question_ids'],
            'agent_code_and_historical_experiment_results_modified':False}
    save(WORK/'deployment_report.json',report)
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
