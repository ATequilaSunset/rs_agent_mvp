"""Prepare the user-confirmed four-question exclusion with byte-preserving backup."""
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from zoneinfo import ZoneInfo

WORK=Path(__file__).resolve().parent
ROOT=WORK.parents[2]
SOURCE=Path('/data/lz/Bench/ThinkGeo/RGB_non_disaster')
STAGE=WORK/'prepared/RGB_non_disaster'
BACKUP=SOURCE.with_name('RGB_non_disaster_backup_before_scope_cleanup_20261216_163935')
REASONS={'27':'User excluded metric buffer / environmental influence threshold questions',
         '303':'User excluded metric buffer / environmental influence threshold questions',
         '368':'User excluded metric buffer / environmental influence threshold questions',
         '163':'User excluded single-vehicle segmentation and area calculation questions'}


def read(p):return json.loads(Path(p).read_text())
def save(p,value):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def inventory(folder):return {str(p.relative_to(folder)):sha(p) for p in sorted(folder.rglob('*')) if p.is_file()}


def validate(folder,expected):
    data=read(folder/'ThinkGeoBench.json')
    vis={str(int(p.stem.split('_',1)[0])):p for p in (folder/'vis').glob('*.png')}
    assert set(data)==set(vis)==expected
    images={f['path'] for r in data.values() for f in r['files']}
    assert images=={str(p.relative_to(folder)) for p in (folder/'image').iterdir() if p.is_file()}
    categories={}
    for p in (folder/'by_category').glob('*.json'):
        rows=read(p);assert not set(categories)&set(rows);categories.update(rows)
    assert categories==data
    index=read(folder/'category_index.json')
    assert set(index['retained'])==expected
    counts=dict(Counter(r['category'] for r in index['retained'].values()))
    assert index['selected_counts']==counts
    cohort=read(folder/'vis_alignment_keep_ids.json')
    assert set(cohort['question_ids'])==set(cohort['visualization_files'])==expected
    atlas=read(folder/'atlas_samples.json')['samples']
    assert {r['question_id'] for r in atlas}==expected and len(atlas)==len(expected)
    assert [r['pdf_page'] for r in atlas]==list(range(1,len(expected)+1))
    for row in atlas:
        assert row['visualization_file']=='vis/'+vis[row['question_id']].name
    for key,p in vis.items():
        assert p.stem.split('_',1)[1]==Path(data[key]['files'][0]['path']).stem
    meta=read(folder/'manifest.json')
    assert meta['retained']==meta['vis_count']==meta['atlas_samples']==len(expected)
    assert meta['unique_images']==len(images) and meta['class_counts']==counts
    assert meta['annotation_sha256']==sha(folder/'ThinkGeoBench.json')
    assert meta['atlas_sha256']==sha(folder/'sample_atlas.pdf')
    info=subprocess.run(['pdfinfo',str(folder/'sample_atlas.pdf')],capture_output=True,text=True,check=True)
    assert int(re.search(r'^Pages:\s+(\d+)',info.stdout,re.M).group(1))==len(expected)
    return {'passed':True,'questions':len(data),'vis_cards':len(vis),'images':len(images),'atlas_pages':len(atlas),
            'main_categories_index_cohort_and_atlas_aligned':True}


def main():
    assert not STAGE.exists() and not BACKUP.exists()
    assert not any(p.is_symlink() for p in SOURCE.rglob('*'))
    original=inventory(SOURCE);save(WORK/'original_files_sha256.json',original)
    protected={str(p.relative_to(ROOT)):sha(p) for p in (ROOT/'src/rs_agent').glob('*.py')}
    protected.update({str(p.relative_to(ROOT)):sha(p) for p in (ROOT/'lz_results').rglob('*') if p.is_file()})
    save(WORK/'project_protected_before.json',protected)
    data=read(SOURCE/'ThinkGeoBench.json');removed=set(REASONS);assert removed<=set(data)
    keep=set(data)-removed;assert len(data)==92 and len(keep)==88
    shutil.copytree(SOURCE,STAGE,copy_function=shutil.copy2);assert inventory(STAGE)==original
    retained={k:r for k,r in data.items() if k in keep};save(STAGE/'ThinkGeoBench.json',retained)
    save(WORK/'removed_records.json',{k:data[k] for k in data if k in removed})
    save(STAGE/'scope_cleanup_removal_reasons.json',REASONS)
    rows=['question_id\tcategory\timage\tquestion\treason']
    idx=read(STAGE/'category_index.json');excluded={}
    for k in sorted(removed,key=int):
        q=next(d['content'] for d in data[k]['dialogs'] if d['role']=='user')
        rows.append('\t'.join([k,idx['retained'][k]['category'],data[k]['files'][0]['path'],q.replace('\t',' ').replace('\n',' '),REASONS[k]]))
        excluded[k]={**idx['retained'][k],'reason':REASONS[k]}
    (STAGE/'removed_scope_questions.tsv').write_text('\n'.join(rows)+'\n')
    idx['retained']={k:r for k,r in idx['retained'].items() if k in keep}
    idx['selected_counts']=dict(Counter(r['category'] for r in idx['retained'].values()))
    idx['excluded_buffer_or_single_vehicle_area_question_ids']=excluded;save(STAGE/'category_index.json',idx)
    for p in (STAGE/'by_category').glob('*.json'):save(p,{k:r for k,r in read(p).items() if k in keep})
    removed_vis=[]
    for p in (STAGE/'vis').glob('*.png'):
        if str(int(p.stem.split('_',1)[0])) in removed:removed_vis.append(str(p.relative_to(STAGE)));p.unlink()
    images={f['path'] for r in retained.values() for f in r['files']};removed_images=[]
    for p in (STAGE/'image').iterdir():
        if p.is_file() and str(p.relative_to(STAGE)) not in images:removed_images.append(str(p.relative_to(STAGE)));p.unlink()
    cohort=read(STAGE/'vis_alignment_keep_ids.json')
    cohort.update(question_ids=sorted(keep,key=int),visualization_files={k:r for k,r in cohort['visualization_files'].items() if k in keep})
    save(STAGE/'vis_alignment_keep_ids.json',cohort)
    old_atlas=read(STAGE/'atlas_samples.json');atlas=[];per_category=Counter()
    pages=WORK/'pdf_pages';pages.mkdir()
    subprocess.run(['pdfseparate',str(SOURCE/'sample_atlas.pdf'),str(pages/'page-%03d.pdf')],check=True)
    pdf_inputs=[]
    for row in old_atlas['samples']:
        if row['question_id'] not in keep:continue
        pdf_inputs.append(str(pages/f'page-{row["pdf_page"]:03d}.pdf'))
        per_category[row['category']]+=1
        atlas.append({**row,'sample_index':per_category[row['category']],'pdf_page':len(atlas)+1})
    new_pdf=STAGE/'sample_atlas.filtered.pdf'
    subprocess.run(['pdfunite',*pdf_inputs,str(new_pdf)],check=True);new_pdf.replace(STAGE/'sample_atlas.pdf')
    save(STAGE/'atlas_samples.json',{'selection':'All 88 current vis cards after user-confirmed scope exclusion',
        'rendering':'Kept existing PDF pages without re-rendering card images; page numbers reindexed',
        'samples':atlas})
    meta=read(STAGE/'manifest.json');meta.update(retained=len(keep),unique_images=len(images),missing_images=0,
        image_bytes=sum((STAGE/p).stat().st_size for p in images),class_counts=idx['selected_counts'],
        atlas_samples=len(atlas),vis_count=len(keep),annotation_sha256=sha(STAGE/'ThinkGeoBench.json'),
        atlas_sha256=sha(STAGE/'sample_atlas.pdf'),removed_scope_buffer_question=3,
        removed_scope_single_vehicle_area_question=1,scope_cleanup_backup=str(BACKUP))
    save(STAGE/'manifest.json',meta)
    (STAGE/'README.md').write_text(f'''# ThinkGeo RGB 非灾害当前题集

当前主 JSON、分类 JSON、分类索引、保留名单和 vis 均对应 **88 道题**，使用 **73 张原图**；图册为 88 页。

2026-12-16 按用户确认范围移除 q0027、q0303、q0368 三道米制缓冲/环保影响阈值题，及 q0163 单辆车分割后计算面积题。普通距离、半径范围计数和存在性题保留；其他对象分割面积题也未扩大删除。
完整删除记录见 removed_scope_questions.tsv 和 scope_cleanup_removal_reasons.json。清理前完整目录备份：`{BACKUP}`。

4 张题卡和 4 张不再被引用的原图已移出当前目录，均可从备份恢复。保留题目内容、原图和 vis PNG 字节不变。
sample_atlas.pdf 仅筛除对应旧页，atlas_samples.json 已重排页码；PDF 合并工具可能不保留原书签，题卡内容与当前页码对应。
vis_alignment_keep_ids.json 已更新，既有 build_subset.py 的最终名单过滤会继续排除这四题。旧构建器重建图册时仍按其原有抽样方式运行。

原有 removed_*.tsv、*_removal_reasons.json 与 vis_alignment_report.json 是历史清理记录。2026-12-12 的 vis 对齐清理前备份和记录保持原样。
q0163 的原图 P0206.png 当前无其他题引用，因此本轮随孤立图片移出，纠正旧 README 中称其为共享图片的说明。
RS Agent 上下游源码、图/答案协议及历史实验产物均未修改，历史含 q0027/q0163 的实验仍可查看。
''')
    result=validate(STAGE,keep)
    assert all(retained[k]==data[k] for k in keep)
    assert all(sha(STAGE/p)==original[p] for p in images)
    assert all(sha(p)==original[str(p.relative_to(STAGE))] for p in (STAGE/'vis').glob('*.png'))
    assert inventory(SOURCE)==original
    report={'prepared_at':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),'source':str(SOURCE),
            'prepared':str(STAGE),'backup':str(BACKUP),'before_questions':len(data),'after_questions':len(keep),
            'removed_question_ids':sorted(removed,key=int),'removed_vis':sorted(removed_vis),
            'removed_orphan_images':sorted(removed_images),'before_images':77,'after_images':len(images),
            'retained_records_and_image_vis_bytes_unchanged':True,'validation':result}
    save(WORK/'preparation_report.json',report);save(STAGE/'scope_cleanup_report.json',report)
    save(WORK/'prepared_files_sha256.json',inventory(STAGE))
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':main()
