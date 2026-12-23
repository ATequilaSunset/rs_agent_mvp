"""Retire only SC-M05 from the active 1220 question package. Keep original provenance."""
import json,hashlib,tarfile,sys,re,os,tempfile,csv,io
from pathlib import Path
root=Path('/data/lz/Bench/DIOR_Spatial_difficult_1220')
out=Path(__file__).resolve().parent
sid='dior-difficult-SC-M05'
g='graphs/annotation_hbb_obb_geometry_v4/'
chk='metadata/file_checksums.json'
def sha(data):return hashlib.sha256(data).hexdigest()
def encode(x):return (json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode()
assert __debug__ and not any(p.is_symlink() for p in root.rglob('*'))
orig={str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*') if p.is_file()}
sums=json.loads(orig[chk])
assert all(sha(orig[p])==h for p,h in sums.items())
bank=orig.copy()
def rows(k):return list(map(json.loads,bank[k].splitlines()))
def record(k):return json.loads(bank[k])
q=rows('questions.jsonl')
assert [x['sequence'] for x in q]==list(range(1,34))
assert q[22]['sample_id']==sid and [x['sequence'] for x in q if x['image_id']=='15320']==[23]
assert q[23]['task_id']=='SC-E01'
dirs=['annotations/15320','samples/'+sid,'00_可视化审核/15320']
remove={p for p in bank if any(p.startswith(d+'/') for d in dirs)}
remove.update(['images/15320.jpg','visualizations/questions/'+sid+'.png',g+'graphs/15320.json'])
assert all(p in sums for p in remove)
for p in remove:del bank[p]
for p,b in list(bank.items()):
    if p.startswith('provenance/'):continue
    if p.endswith(('.jsonl','.csv')):
        lines=b.splitlines(True)
        filtered=[l for l in lines if sid.encode() not in l and not(p=='images.jsonl' and json.loads(l)['image_id']=='15320')]
        assert len(lines)-len(filtered)<=1
        bank[p]=b''.join(filtered)
    if p.endswith('/sample_ids.json'):
        ids=record(p)
        if sid in ids:ids.remove(sid);bank[p]=encode(ids)
    if p.endswith('/index.html'):
        s=b.decode().replace(sid,'dior-difficult-SC-E01')
        s,n=re.subn(r'(\d+) of 33',lambda m:f"{int(m[1])-(int(m[1])>23)} of 32",s)
        assert n==1,p
        bank[p]=s.encode()
m=record('manifest.json')
for k in ['question_count','unique_image_count','existing_answer_count']:m[k]=32
for k in ['hbb_count','obb_count','obb_matched']:assert m[k]==189;m[k]=179
m['answer_kind_counts']['bboxes']=20
m['source_counts']['dior_difficult_1220']=32
sc=m['spatial_constraint_solving']
sc['question_count']=14
sc['subtypes']['multi_reference_constraint']=4
bank['manifest.json']=encode(m)
v=record('metadata/verification.json')
removed=v['samples'].pop('SC-M05')
assert removed['image_id']=='15320' and removed['nodes']==10
bank['metadata/verification.json']=encode(v)
m=record(g+'manifest.json')
assert m['graphs'].pop('15320')==sha(orig[g+'graphs/15320.json'])
m.update(question_count=32,image_count=32,inputs_sha256=sha(bank[g+'inputs.jsonl']))
bank[g+'manifest.json']=encode(m)
def edit(k,*pairs):
    s=bank[k].decode()
    for src,dst in pairs:
        assert src in s,(k,src)
        s=s.replace(src,dst)
    bank[k]=s.encode()
edit('scripts/verify_package.py',('==33','==32'),("in 'MEX' for j in range(1,6)","in 'MEX' for j in range(1,5 if c=='M' else 6)"))
edit('README.md',('33 题','32 题'),('新增 15 道','新增 14 道'),('序号 19 至 33','序号 19 至 22、24 至 33'),('SC-M05','SC-M04'))
shared=[('33 张原图','32 张原图'),('189 个','179 个'),('多参照物求解 · 5 道','多参照物求解 · 4 道'),('15 题双语表','14 题双语表')]
s=bank['index.md'].decode()
edit('index.md',*shared,('33 道题','32 道题'),('sc-m01) | 5 |','sc-m01) | 4 |'),(' · [SC-M05](#q-sc-m05)',''),(s[s.index('<a id="q-sc-m05"'):s.index('<a id="group-sc-e01"')],''))
s=bank['index.html'].decode()
i=s.index(sid)
edit('index.html',*shared,('33 题','32 题'),(s[s.rindex('<article',0,i):s.index('</article>',i)+10],''))
bank[chk]=encode({p:sha(bank[p]) for p in sums if p in bank})
assert rows('questions.jsonl')==q[:22]+q[23:]
ids=[r['sample_id'] for r in rows('questions.jsonl')]
for p in ['inputs.jsonl','labels/answers_and_task_labels.jsonl',g+'inputs.jsonl','metadata/bilingual_questions.jsonl']:
    assert [r['sample_id'] for r in rows(p)]==ids,p
assert len(rows('images.jsonl'))==len(m['graphs'])==len(v['samples'])==32
assert bank[g+'inputs.jsonl'].splitlines(True)[21]==(out/'inputs.jsonl').read_bytes()
for p,b in bank.items():
    if p.startswith('provenance/'):continue
    assert b'SC-M05' not in b and b'15320' not in b and b'sc-m05' not in b,p
    if p.endswith('questions.csv'):
        assert [r['sample_id'] for r in csv.DictReader(io.StringIO(b.decode('utf-8-sig')))]==[r['sample_id'] for r in rows(p[:-3]+'jsonl')]
    if p.startswith('by_') and p.endswith('questions.jsonl'):
        assert [r['sample_id'] for r in rows(p)]==record(p.replace('questions.jsonl','sample_ids.json'))
    if p.endswith(('.html','.md')):
        for link in re.findall(r'(?:src="|href="|\]\()([^")]+)',b.decode()):
            if link.startswith('#'):assert f'id="{link[1:]}"' in b.decode(),(p,link)
            else:assert str((root/p).parent.joinpath(link).resolve().relative_to(root)) in bank,(p,link)
changed=sorted(p for p in bank if bank[p]!=orig[p])
affected=changed+sorted(remove)
archive=out/'archive_before_q0023.tar.gz'
if not archive.exists():
    with tarfile.open(archive,'x:gz') as tar:
        for p in affected:tar.add(root/p,arcname=p,recursive=False)
with tarfile.open(archive) as tar:
    assert tar.getnames()==affected and all(tar.extractfile(p).read()==orig[p] for p in affected)
print('verified backup',sha(archive.read_bytes()),'updates',len(changed),'removed files',len(remove),'samples',len(ids))
if sys.argv[1:]==['--apply']:
    assert all((root/p).read_bytes()==b for p,b in orig.items())
    def replace(p,data):
        path=root/p
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
            tmp.write(data)
        os.chmod(tmp.name,0o644)
        os.replace(tmp.name,path)
    try:
        for p in changed:replace(p,bank[p])
        for p in sorted(remove):(root/p).unlink()
        for d in dirs:(root/d).rmdir()
        assert all((root/p).read_bytes()==bank[p] for p in bank)
        assert all(not (root/p).exists() for p in remove)
    except BaseException:
        for p in affected:
            (root/p).parent.mkdir(exist_ok=True)
            if not (root/p).exists() or (root/p).read_bytes()!=orig[p]:replace(p,orig[p])
        raise
    print('Applied and verified all files.')

