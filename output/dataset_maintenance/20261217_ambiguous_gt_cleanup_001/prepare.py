"""Prepare a reversible exclusion of questions with undefined semantic GT."""
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from zoneinfo import ZoneInfo

WORK = Path(__file__).resolve().parent
ROOT = WORK.parents[2]
SOURCE = Path('/data/lz/Bench/ThinkGeo/RGB_non_disaster')
STAGE = WORK / 'prepared/RGB_non_disaster'
BACKUP = SOURCE.with_name('RGB_non_disaster_backup_before_ambiguous_gt_20261217_001')


def read(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def inventory(folder):
    return {str(p.relative_to(folder)): sha(p) for p in sorted(folder.rglob('*')) if p.is_file()}


def validate(folder, expected):
    data = read(folder / 'ThinkGeoBench.json')
    cards = list((folder / 'vis').glob('*.png'))
    vis = {str(int(p.stem.split('_', 1)[0])): p for p in cards}
    assert len(vis) == len(cards) and set(data) == set(vis) == expected
    images = {f['path'] for row in data.values() for f in row['files']}
    assert images == {str(p.relative_to(folder)) for p in (folder / 'image').iterdir() if p.is_file()}
    categories = {}
    for path in (folder / 'by_category').glob('*.json'):
        rows = read(path)
        assert not set(categories) & set(rows)
        categories.update(rows)
    assert categories == data
    index = read(folder / 'category_index.json')
    assert set(index['retained']) == expected
    counts = dict(Counter(r['category'] for r in index['retained'].values()))
    assert index['selected_counts'] == counts
    cohort = read(folder / 'vis_alignment_keep_ids.json')
    assert set(cohort['question_ids']) == set(cohort['visualization_files']) == expected
    atlas = read(folder / 'atlas_samples.json')['samples']
    assert {r['question_id'] for r in atlas} == expected and len(atlas) == len(expected)
    assert [r['pdf_page'] for r in atlas] == list(range(1, len(expected) + 1))
    for row in atlas:
        assert row['visualization_file'] == 'vis/' + vis[row['question_id']].name
    for key, path in vis.items():
        assert path.stem.split('_', 1)[1] == Path(data[key]['files'][0]['path']).stem
    meta = read(folder / 'manifest.json')
    assert meta['retained'] == meta['vis_count'] == meta['atlas_samples'] == len(expected)
    assert meta['unique_images'] == len(images) and meta['class_counts'] == counts
    assert meta['annotation_sha256'] == sha(folder / 'ThinkGeoBench.json')
    assert meta['atlas_sha256'] == sha(folder / 'sample_atlas.pdf')
    info = subprocess.run(['pdfinfo', str(folder / 'sample_atlas.pdf')], capture_output=True, text=True, check=True)
    assert int(re.search(r'^Pages:\s+(\d+)', info.stdout, re.M).group(1)) == len(expected)
    return {'passed': True, 'questions': len(data), 'vis_cards': len(vis), 'images': len(images),
            'atlas_pages': len(atlas), 'main_categories_index_cohort_and_atlas_aligned': True}


def main():
    scope = read(WORK / 'scope.json')
    reasons = scope['reasons']
    assert not STAGE.exists() and not BACKUP.exists()
    assert not any(p.is_symlink() for p in SOURCE.rglob('*'))
    original = inventory(SOURCE)
    save(WORK / 'original_files_sha256.json', original)
    protected = {str(p.relative_to(ROOT)): sha(p) for folder in ['src/rs_agent', 'prompts', 'configs']
                 for p in (ROOT / folder).rglob('*') if p.is_file() and p.suffix in {'.py', '.txt', '.json', '.yaml'}}
    protected['AGENTS.md'] = sha(ROOT / 'AGENTS.md')
    protected.update({str(p.relative_to(ROOT)): sha(p) for p in (ROOT / 'lz_results').rglob('*') if p.is_file()})
    save(WORK / 'project_protected_before.json', protected)
    print('SOURCE_AND_HISTORY_SNAPSHOTTED', len(protected), flush=True)
    data = read(SOURCE / 'ThinkGeoBench.json')
    removed = set(reasons)
    assert removed <= set(data) and len(data) == scope['expected_before']
    keep = set(data) - removed
    assert len(keep) == scope['expected_after']
    validate(SOURCE, set(data))
    shutil.copytree(SOURCE, STAGE, copy_function=shutil.copy2)
    assert inventory(STAGE) == original
    retained = {key: row for key, row in data.items() if key in keep}
    save(STAGE / 'ThinkGeoBench.json', retained)
    save(WORK / 'removed_records.json', {key: data[key] for key in data if key in removed})
    save(STAGE / 'ambiguous_gt_removal_reasons.json', reasons)
    rows = ['question_id\tcategory\timage\tquestion\treason']
    index = read(STAGE / 'category_index.json')
    excluded = {}
    review = []
    for key in sorted(removed, key=int):
        question = next(d['content'] for d in data[key]['dialogs'] if d['role'] == 'user')
        rows.append('\t'.join([key, index['retained'][key]['category'], data[key]['files'][0]['path'],
                                question.replace('\t', ' ').replace('\n', ' '), reasons[key]]))
        excluded[key] = {**index['retained'][key], 'reason': reasons[key]}
        review.append({'question_id': key, 'question': question, 'gt_answer': data[key].get('gt_answer'),
                       'evaluation': data[key].get('evaluation'), 'reason': reasons[key]})
    (STAGE / 'removed_ambiguous_gt_questions.tsv').write_text('\n'.join(rows) + '\n')
    save(WORK / 'reviewed_exclusions.json', review)
    index['retained'] = {key: row for key, row in index['retained'].items() if key in keep}
    index['selected_counts'] = dict(Counter(row['category'] for row in index['retained'].values()))
    index['excluded_ambiguous_gt_question_ids'] = excluded
    save(STAGE / 'category_index.json', index)
    for path in (STAGE / 'by_category').glob('*.json'):
        save(path, {key: row for key, row in read(path).items() if key in keep})
    removed_vis = []
    for path in (STAGE / 'vis').glob('*.png'):
        if str(int(path.stem.split('_', 1)[0])) in removed:
            removed_vis.append(str(path.relative_to(STAGE)))
            path.unlink()
    images = {f['path'] for row in retained.values() for f in row['files']}
    orphan_images = []
    for path in (STAGE / 'image').iterdir():
        if path.is_file() and str(path.relative_to(STAGE)) not in images:
            orphan_images.append(str(path.relative_to(STAGE)))
            path.unlink()
    cohort = read(STAGE / 'vis_alignment_keep_ids.json')
    cohort.update(question_ids=sorted(keep, key=int),
                  visualization_files={key: row for key, row in cohort['visualization_files'].items() if key in keep},
                  selection='Current vis cohort after excluding q0034/q0334/q0353 with ambiguous semantic GT')
    save(STAGE / 'vis_alignment_keep_ids.json', cohort)
    old_atlas = read(SOURCE / 'atlas_samples.json')
    atlas, counts = [], Counter()
    for row in old_atlas['samples']:
        if row['question_id'] not in keep:
            continue
        counts[row['category']] += 1
        atlas.append({**row, 'sample_index': counts[row['category']], 'pdf_page': len(atlas) + 1})
    save(STAGE / 'atlas_samples.json', {'selection': f'All {len(keep)} current vis cards after ambiguous-GT exclusion',
        'rendering': 'Rebuilt directly from unchanged retained vis PNG cards; one card per page; pages reindexed', 'samples': atlas})
    new_pdf = STAGE / 'sample_atlas.filtered.pdf'
    subprocess.run(['/usr/bin/python3', '-B', str(WORK / 'build_atlas_from_cards.py'), str(STAGE), str(new_pdf)], check=True)
    new_pdf.replace(STAGE / 'sample_atlas.pdf')
    meta = read(STAGE / 'manifest.json')
    meta.update(retained=len(keep), unique_images=len(images), missing_images=0,
                image_bytes=sum((STAGE / name).stat().st_size for name in images),
                class_counts=index['selected_counts'], atlas_samples=len(atlas), vis_count=len(keep),
                annotation_sha256=sha(STAGE / 'ThinkGeoBench.json'), atlas_sha256=sha(STAGE / 'sample_atlas.pdf'),
                atlas_rendering='Rebuilt directly from unchanged retained vis PNG cards',
                removed_ambiguous_gt_question=len(removed), ambiguous_gt_cleanup_backup=str(BACKUP))
    save(STAGE / 'manifest.json', meta)
    (STAGE / 'README.md').write_text(f'''# ThinkGeo RGB 非灾害当前题集

当前主 JSON、分类 JSON、分类索引、保留名单和 vis 均对应 **{len(keep)} 道题**，使用 **{len(images)} 张原图**，图册为 {len(atlas)} 页。

2026-12-17 按用户要求清理 GT 定义模糊或缺少有效判据的题目：q0034（严重影响树木生长无判据）、q0334（由框面积推断飞机类别）、q0353（由框面积推断车型）。普通空间测量、计数、长度/大小比较和可见场地占用题保留。

清理前完整 87 题目录备份：`{BACKUP}`。删除明细见 removed_ambiguous_gt_questions.tsv 与 ambiguous_gt_removal_reasons.json；移除题目的原始记录另存于项目维护目录 removed_records.json。三张不再被保留题引用的原图及对应 vis 题卡在完整备份中保留。

此前 q0010 图文不符、q0027/q0303/q0368 缓冲/环保阈值、q0163 单车辆分割面积等删除仍有效。既有删除清单、清理记录、历史备份与实验产物保持原样。

vis_alignment_keep_ids.json 已更新，构建器重建时沿用最终名单。保留记录内容、原图与 vis 字节不变；图册直接从保留的原始 vis PNG 题卡重建为一题一页，避免旧 PDF 的损坏交叉引用，PDF 对象和书签可能变化。
''')
    result = validate(STAGE, keep)
    assert all(retained[key] == data[key] for key in keep)
    assert all(sha(STAGE / name) == original[name] for name in images)
    assert all(sha(path) == original[str(path.relative_to(STAGE))] for path in (STAGE / 'vis').glob('*.png'))
    assert inventory(SOURCE) == original
    report = {'prepared_at': datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(), 'source': str(SOURCE),
              'prepared': str(STAGE), 'backup': str(BACKUP), 'before_questions': len(data), 'after_questions': len(keep),
              'removed_question_ids': sorted(removed, key=int), 'removed_vis': sorted(removed_vis),
              'removed_orphan_images': sorted(orphan_images), 'before_images': len({f['path'] for v in data.values() for f in v['files']}),
              'after_images': len(images), 'retained_records_and_image_vis_bytes_unchanged': True,
              'atlas_rebuilt_from_unchanged_vis': True, 'validation': result}
    save(WORK / 'preparation_report.json', report)
    save(STAGE / 'ambiguous_gt_cleanup_report.json', report)
    save(WORK / 'prepared_files_sha256.json', inventory(STAGE))
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == '__main__':
    main()
