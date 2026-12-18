"""Apply the prepared exclusion with a full original backup and rollback."""
from datetime import datetime
import os
import shutil
from zoneinfo import ZoneInfo

from prepare import WORK, ROOT, SOURCE, STAGE, BACKUP, inventory, read, save, validate, sha


def main():
    pending = SOURCE.with_name('.RGB_non_disaster_ambiguous_gt_pending_20261217_001')
    failed = SOURCE.with_name('.RGB_non_disaster_ambiguous_gt_failed_20261217_001')
    assert not pending.exists() and not BACKUP.exists() and not failed.exists()
    original = read(WORK / 'original_files_sha256.json')
    prepared = read(WORK / 'prepared_files_sha256.json')
    assert inventory(SOURCE) == original and inventory(STAGE) == prepared
    keep = set(read(STAGE / 'ThinkGeoBench.json'))
    shutil.copytree(STAGE, pending, copy_function=shutil.copy2)
    assert inventory(pending) == prepared
    validate(pending, keep)
    assert inventory(SOURCE) == original
    os.rename(SOURCE, BACKUP)
    try:
        os.rename(pending, SOURCE)
    except BaseException:
        os.rename(BACKUP, SOURCE)
        raise
    try:
        assert inventory(SOURCE) == prepared and inventory(BACKUP) == original
        result = validate(SOURCE, keep)
        protected = read(WORK / 'project_protected_before.json')
        changes = [p for p, digest in protected.items() if not (ROOT / p).exists() or sha(ROOT / p) != digest]
        assert not changes, changes
    except BaseException:
        os.rename(SOURCE, failed)
        os.rename(BACKUP, SOURCE)
        raise
    report = {'applied_at': datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(), 'status': 'completed',
              'directory': str(SOURCE), 'complete_original_backup': str(BACKUP),
              'removed_question_ids': read(WORK / 'scope.json')['remove_question_ids'], 'validation': result,
              'backup_byte_integrity': True, 'retained_question_image_vis_values_unchanged': True,
              'source_and_historical_experiment_files_changed': changes}
    save(WORK / 'deployment_report.json', report)
    print(report, flush=True)


if __name__ == '__main__':
    main()
