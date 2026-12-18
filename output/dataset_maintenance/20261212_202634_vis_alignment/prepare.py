"""Prepare a reviewable, reversible vis-aligned dataset inside the workspace."""
from collections import Counter
from datetime import datetime
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from zoneinfo import ZoneInfo

from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

sys.dont_write_bytecode=True

WORK=Path(__file__).resolve().parent
SOURCE=Path('/data/lz/Bench/ThinkGeo/RGB_non_disaster')
STAGE=WORK/'prepared/RGB_non_disaster'
BACKUP=SOURCE.with_name('RGB_non_disaster_backup_before_vis_alignment_20261212_202634')


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads(Path(path).read_text())
def save(path,value):Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
def inventory(folder):return {str(p.relative_to(folder)):sha(p) for p in sorted(folder.rglob('*')) if p.is_file()}


def validate(folder,expected):
    data=read(folder/'ThinkGeoBench.json')
    vis={str(int(p.name.split('_',1)[0])):p for p in (folder/'vis').glob('*.png')}
    assert set(data)==set(vis)==expected
    images={f['path'] for r in data.values() for f in r['files']}
    assert images=={str(p.relative_to(folder)) for p in (folder/'image').iterdir() if p.is_file()}
    combined={}
    for p in sorted((folder/'by_category').glob('*.json')):
        rows=read(p)
        assert not (set(rows)&set(combined))
        assert all(value==data[key] for key,value in rows.items())
        combined.update(rows)
    assert combined==data
    idx=read(folder/'category_index.json')
    assert set(idx['retained'])==expected
    assert idx['selected_counts']==dict(Counter(v['category'] for v in idx['retained'].values()))
    atlas=read(folder/'atlas_samples.json')['samples']
    assert len(atlas)==len(expected) and {x['question_id'] for x in atlas}==expected
    for key,p in vis.items():
        assert p.stem.split('_',1)[1]==Path(data[key]['files'][0]['path']).stem
    meta=read(folder/'manifest.json')
    assert meta['retained']==len(data) and meta['unique_images']==len(images)
    assert meta['annotation_sha256']==sha(folder/'ThinkGeoBench.json')
    assert meta['atlas_sha256']==sha(folder/'sample_atlas.pdf')
    assert meta['atlas_samples']==len(atlas)==meta['vis_count']
    pdfinfo=shutil.which('pdfinfo')
    if pdfinfo:
        result=subprocess.run([pdfinfo,str(folder/'sample_atlas.pdf')],capture_output=True,text=True,check=True)
        match=re.search(r'^Pages:\s+(\d+)',result.stdout,re.M)
        assert match and int(match.group(1))==len(expected)
    return {'passed':True,'questions':len(data),'visualizations':len(vis),'unique_images':len(images),
            'atlas_pages':len(atlas),'record_values_unchanged':True,'category_sets_match':True}


def main():
    assert not STAGE.exists() and not BACKUP.exists()
    assert not any(p.is_symlink() for p in SOURCE.rglob('*'))
    before=inventory(SOURCE)
    save(WORK/'original_files_sha256.json',before)
    data=read(SOURCE/'ThinkGeoBench.json')
    vis={}
    for p in sorted((SOURCE/'vis').iterdir()):
        match=re.fullmatch(r'(\d+)_(.+)\.png',p.name)
        assert match,p.name
        key=str(int(match.group(1)))
        assert key not in vis and key in data
        assert match.group(2)==Path(data[key]['files'][0]['path']).stem
        vis[key]=p.name
    keep=set(vis);removed=set(data)-keep
    assert len(keep)==92 and len(removed)==31
    shutil.copytree(SOURCE,STAGE,copy_function=shutil.copy2)
    assert inventory(STAGE)==before
    retained={key:value for key,value in data.items() if key in keep}
    save(STAGE/'ThinkGeoBench.json',retained)
    save(WORK/'removed_records.json',{key:data[key] for key in data if key in removed})
    images={f['path'] for row in retained.values() for f in row['files']}
    removed_images=[]
    for p in sorted((STAGE/'image').iterdir()):
        assert p.is_file()
        if str(p.relative_to(STAGE)) not in images:
            removed_images.append(str(p.relative_to(STAGE)));p.unlink()
    index=read(STAGE/'category_index.json')
    reasons={key:{**index['retained'][key],'reason':'No matching question card in vis/; retained in full pre-cleanup backup.'}
             for key in data if key in removed}
    index['retained']={key:row for key,row in index['retained'].items() if key in keep}
    counts=dict(Counter(row['category'] for row in index['retained'].values()))
    index['selected_counts']=counts
    index['excluded_without_vis_question_ids']=reasons
    save(STAGE/'category_index.json',index)
    for p in sorted((STAGE/'by_category').glob('*.json')):
        save(p,{key:row for key,row in read(p).items() if key in keep})
    save(STAGE/'vis_alignment_keep_ids.json',{'selection':'Exact question ID set of current vis/*.png filenames',
        'question_ids':sorted(keep,key=int),'visualization_files':{key:vis[key] for key in sorted(keep,key=int)}})
    lines=['question_id\tcategory\timage\tquestion\treason']
    for key in sorted(removed,key=int):
        question=' '.join(
            d['content'].replace('\t',' ').replace('\n',' ') for d in data[key]['dialogs'] if d.get('role')=='user')
        lines.append('\t'.join([key,reasons[key]['category'],data[key]['files'][0]['path'],question,'No matching vis question card']))
    (STAGE/'removed_no_vis_questions.tsv').write_text('\n'.join(lines)+'\n')

    # Make the existing builder retain this explicit cohort on future rebuilds.
    builder_path=STAGE/'build_subset.py'
    builder=builder_path.read_text()
    anchor="    files=sorted({f['path'] for r in kept.values() for f in r['files']})\n"
    assert builder.count(anchor)==1
    block='''    # Optional final cohort restriction created by the vis-alignment cleanup.
    no_vis_removed={}
    alignment=Path(__file__).resolve().parent/'vis_alignment_keep_ids.json'
    if alignment.is_file():
        aligned_ids=set(json.loads(alignment.read_text(encoding='utf-8'))['question_ids'])
        assert aligned_ids<=set(kept), 'The saved vis cohort references excluded/unknown IDs'
        for qid in list(kept):
            if qid not in aligned_ids:
                category=index[qid]['category']
                no_vis_removed[qid]=dict(index[qid],reason='No matching card in the saved vis cohort')
                del kept[qid];del index[qid];classes[category].remove(qid)
        assert set(kept)==aligned_ids
'''
    builder=builder.replace(anchor,block+anchor)
    old="'excluded_pool_radius_question_ids':pool_radius_removed})"
    assert builder.count(old)==1
    builder=builder.replace(old,"'excluded_pool_radius_question_ids':pool_radius_removed,'excluded_without_vis_question_ids':no_vis_removed})")
    old="'removed_pool_radius_question':len(pool_radius_removed),'retained':len(kept)"
    assert builder.count(old)==1
    builder=builder.replace(old,"'removed_pool_radius_question':len(pool_radius_removed),'removed_no_vis_question':len(no_vis_removed),'retained':len(kept)")
    compile(builder,str(builder_path),'exec');builder_path.write_text(builder)

    spec=importlib.util.spec_from_file_location('subset_builder',builder_path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    pdf=canvas.Canvas(str(STAGE/'sample_atlas.pdf'),pageCompression=1)
    pdf.setTitle('ThinkGeo RGB non-disaster | all 92 vis question cards')
    samples=[];page=0
    for category,_,_,_ in module.GROUPS:
        keys=[key for key in sorted(keep,key=int) if index['retained'][key]['category']==category]
        for sequence,key in enumerate(keys,1):
            page+=1;preview=STAGE/'vis'/vis[key]
            with Image.open(preview) as im:
                width,height=im.size
                stream=io.BytesIO();im.convert('RGB').save(stream,format='JPEG',quality=94,subsampling=0);stream.seek(0)
            pdf.setPageSize((900,900*height/width))
            pdf.drawImage(ImageReader(stream),0,0,width=900,height=900*height/width)
            pdf.bookmarkPage(key);pdf.addOutlineEntry(f'{category} / Q{int(key):04d}',key,level=0)
            pdf.showPage()
            record=retained[key];rel=record['files'][0]['path']
            with Image.open(STAGE/rel) as original:
                boxes,_,ignored=module.recorded_labels(record,rel,original.size)
            samples.append({'category':category,'sample_index':sequence,'question_id':key,'image':rel,
                'visualization_file':'vis/'+vis[key],'pdf_page':page,'gt_answer':record.get('gt_answer'),
                'reference_boxes':boxes,'ignored_coordinate_count':ignored})
            if page%20==0:print(f'ATLAS_PAGES {page}/92',flush=True)
    pdf.save()
    save(STAGE/'atlas_samples.json',{'selection':'All existing vis question cards; same exact 92 IDs as ThinkGeoBench.json',
        'rendering':'One existing PNG card per page, embedded as high-quality JPEG; original PNG files unchanged','samples':samples})
    manifest=read(STAGE/'manifest.json')
    manifest.update(retained=len(retained),unique_images=len(images),missing_images=0,
        image_bytes=sum((STAGE/p).stat().st_size for p in images),class_counts=counts,atlas_samples=len(samples),
        annotation_sha256=sha(STAGE/'ThinkGeoBench.json'),atlas_sha256=sha(STAGE/'sample_atlas.pdf'),
        vis_count=len(vis),removed_no_vis_question=len(removed),selection_basis='vis/*.png question IDs',
        pre_alignment_backup=str(BACKUP))
    save(STAGE/'manifest.json',manifest)
    (STAGE/'README.md').write_text(f'''# ThinkGeo RGB 非灾害题集：与 vis 对齐

当前主 JSON、分类 JSON、分类索引及 vis 均对应 **92 道题**，共享 **77 张原图**。
题号来自 vis 文件名的数字前缀；没有对应题卡的 31 道题已移出当前集合。
vis PNG 与保留原图的字节内容保持不变。sample_atlas.pdf 打包全部 92 张题卡，atlas_samples.json 记录页码。

完整清理前目录备份：`{BACKUP}`。
移出的题号与原因见 removed_no_vis_questions.tsv；完整原记录仍在备份的 ThinkGeoBench.json。
原有 removed_*.tsv 和 *_removal_reasons.json 是历史排除记录，不是当前题库。

vis_alignment_keep_ids.json 固定本次 92 个题号；build_subset.py 已增加最终名单过滤，避免重建时恢复为旧 123 题。
该旧构建器重建时仍会抽取部分题目制作示例图册；当前图册则包含全部 vis 题卡。若以后更改 vis，应先重新同步名单和索引。

本次只维护数据目录，未修改 RS Agent 上下游实现或历史实验结果。q0138 已移出当前题集，其历史 exp8 实验仍保持原样；q0163 及共享图片 P0206.png 继续保留。
''')
    validation=validate(STAGE,keep)
    assert all(retained[key]==data[key] for key in keep)
    assert all(sha(STAGE/'vis'/name)==before['vis/'+name] for name in vis.values())
    assert all(sha(STAGE/rel)==before[rel] for rel in images)
    result={'prepared_at':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),'source':str(SOURCE),'prepared':str(STAGE),
        'backup':str(BACKUP),'before_questions':len(data),'after_questions':len(retained),
        'before_images':101,'after_images':len(images),'removed_question_ids':sorted(removed,key=int),
        'removed_image_files':removed_images,'class_counts':counts,'vis_files_unchanged':True,
        'retained_record_values_unchanged':True,'validation':validation}
    save(WORK/'preparation_report.json',result)
    save(STAGE/'vis_alignment_report.json',result)
    save(WORK/'prepared_files_sha256.json',inventory(STAGE))
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':main()
