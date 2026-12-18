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
ACTIVE=Path('/data/lz/pythonProjects/RS_Agent_MVP/lz_results/exp_thinkgeo/q0010_q0080_q0081_q0099_q0129_q0279_q0311_q0328_q0379_q0408/length_occupancy_hbb_20261216_175841')
SOURCE=Path('/data/lz/Bench/ThinkGeo/RGB_non_disaster')
STAGE=WORK/'prepared/RGB_non_disaster'
BACKUP=SOURCE.with_name('RGB_non_disaster_backup_before_q0010_mismatch_20261216_175841')
REASONS={'10':'User confirmed question/image mismatch: question asks tennis courts and parking entrance, supplied image is airport apron'}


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
    protected.update({str(p.relative_to(ROOT)):sha(p) for p in (ROOT/'lz_results').rglob('*') if p.is_file() and not p.is_relative_to(ACTIVE)})
    save(WORK/'project_protected_before.json',protected)
    data=read(SOURCE/'ThinkGeoBench.json');removed=set(REASONS);assert removed<=set(data)
    keep=set(data)-removed;assert len(data)==88 and len(keep)==87
    shutil.copytree(SOURCE,STAGE,copy_function=shutil.copy2);assert inventory(STAGE)==original
    retained={k:r for k,r in data.items() if k in keep};save(STAGE/'ThinkGeoBench.json',retained)
    save(WORK/'removed_records.json',{k:data[k] for k in data if k in removed})
    save(STAGE/'q0010_mismatch_removal_reasons.json',REASONS)
    rows=['question_id\tcategory\timage\tquestion\treason']
    idx=read(STAGE/'category_index.json');excluded={}
    for k in sorted(removed,key=int):
        q=next(d['content'] for d in data[k]['dialogs'] if d['role']=='user')
        rows.append('\t'.join([k,idx['retained'][k]['category'],data[k]['files'][0]['path'],q.replace('\t',' ').replace('\n',' '),REASONS[k]]))
        excluded[k]={**idx['retained'][k],'reason':REASONS[k]}
    (STAGE/'removed_image_text_mismatch_questions.tsv').write_text('\n'.join(rows)+'\n')
    idx['retained']={k:r for k,r in idx['retained'].items() if k in keep}
    idx['selected_counts']=dict(Counter(r['category'] for r in idx['retained'].values()))
    idx['excluded_image_text_mismatch_question_ids']=excluded;save(STAGE/'category_index.json',idx)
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
    save(STAGE/'atlas_samples.json',{'selection':'All 87 current vis cards after q0010 question/image mismatch exclusion',
        'rendering':'Kept existing PDF pages without re-rendering card images; page numbers reindexed',
        'samples':atlas})
    meta=read(STAGE/'manifest.json');meta.update(retained=len(keep),unique_images=len(images),missing_images=0,
        image_bytes=sum((STAGE/p).stat().st_size for p in images),class_counts=idx['selected_counts'],
        atlas_samples=len(atlas),vis_count=len(keep),annotation_sha256=sha(STAGE/'ThinkGeoBench.json'),
        atlas_sha256=sha(STAGE/'sample_atlas.pdf'),removed_image_text_mismatch_question=1,question_image_mismatch_backup=str(BACKUP))
    save(STAGE/'manifest.json',meta)
    (STAGE/'README.md').write_text(f'''# ThinkGeo RGB 非灾害当前题集

当前主 JSON、分类 JSON、分类索引、保留名单和 vis 均对应 **87 道题**，使用 **73 张原图**，图册为 87 页。

2026-12-16 按用户确认删除图文不符的 q0010：题目描述网球场与停车场入口，原图 P1492.png 主要为机场停机坪。当前集合移除对应题卡，P1492.png 仍供 q0057、q0068 等保留题引用，所以保留原图。
清理前完整 88 题目录备份：`{BACKUP}`。移除记录见 removed_image_text_mismatch_questions.tsv、q0010_mismatch_removal_reasons.json。

此前 q0027、q0303、q0368 缓冲/环保阈值题和 q0163 单车辆分割面积题仍排除，旧 removed_scope_questions.tsv 与 scope_cleanup_report.json 保持历史原样。
vis_alignment_keep_ids.json 已更新，既有构建器重建时会继续按最终名单排除 q0010。图册筛掉该题页并重排页码，保留题卡和原图字节不变；PDF 合并可能不保留原书签。
原有删除记录、2026-12-12 vis 对齐记录与历史备份均保留。RS Agent 历史实验不会因当前题库删除而改写。
''')

    result=validate(STAGE,keep)
    assert all(retained[k]==data[k] for k in keep)
    assert all(sha(STAGE/p)==original[p] for p in images)
    assert all(sha(p)==original[str(p.relative_to(STAGE))] for p in (STAGE/'vis').glob('*.png'))
    assert inventory(SOURCE)==original
    report={'prepared_at':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),'source':str(SOURCE),
            'prepared':str(STAGE),'backup':str(BACKUP),'before_questions':len(data),'after_questions':len(keep),
            'removed_question_ids':sorted(removed,key=int),'removed_vis':sorted(removed_vis),
            'removed_orphan_images':sorted(removed_images),'before_images':73,'after_images':len(images),
            'retained_records_and_image_vis_bytes_unchanged':True,'validation':result}
    save(WORK/'preparation_report.json',report);save(STAGE/'q0010_mismatch_cleanup_report.json',report)
    save(WORK/'prepared_files_sha256.json',inventory(STAGE))
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':main()
