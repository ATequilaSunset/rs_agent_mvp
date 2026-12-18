from pathlib import Path
import json, re, shutil, random, hashlib, yaml
from PIL import Image
base=Path(__file__).resolve().parent
src=Path('output/dataset_coverage/thinkgeo_remaining_20261217_001/report.md')
cov=json.loads(src.with_name('coverage.json').read_text())
data=Path(cov['dataset'])
sha=lambda f: hashlib.sha256(f.read_bytes()).hexdigest()
assert sha(data)==cov['dataset_sha256']
bank=json.loads(data.read_text())
pool=re.findall(r'^\| (q\d+) \|',src.read_text(),re.M)
assert len(set(pool))==len(pool)==22
seed=20261217
ids=sorted(random.Random(seed).sample(pool,10))
assert '_'.join(ids)==base.name
inputs=base/'inputs'
(inputs/'images').mkdir(parents=True,exist_ok=True)
names=[]
for i in ids:
 k=str(int(i[1:]))
 rec=bank[k]
 ref=next(x for x in cov['untested_cases'] if x['question_id']==k)
 q=rec['dialogs'][0]['content'].strip()
 assert rec['dialogs'][0]['role']=='user' and q==ref['question_en'].strip() and q in src.read_text()
 image=data.parent/rec['files'][0]['path']
 assert [rec['files'][0]['path']]==ref['images']
 dst=inputs/'images'/(i+image.suffix)
 shutil.copyfile(image,dst)
 with Image.open(dst) as im:
  names.append(dict(sample_id='thinkgeo_'+i,question=q,image=str(dst.relative_to(inputs)),image_size=dict(width=im.width,height=im.height)))
 print(i,im.size,image)
(inputs/'inputs.jsonl').write_text(''.join(json.dumps(n,ensure_ascii=False)+'\n' for n in names))
(base/'selection.json').write_text(json.dumps(dict(source=str(src),source_sha256=sha(src),dataset=str(data),dataset_sha256=sha(data),seed=seed,method='sorted(random.Random(seed).sample(report_table,10))',pool=pool,selected=ids,images={n['image']:sha(inputs/n['image']) for n in names}),indent=2)+'\n')
config=yaml.safe_load(Path('configs/react_extraction_ngram_sharded.yaml').read_text())
config['upstream']['physical_gpus']='3,7,1,5,6,4'
config['physical_tool_gpu']='7'
config['upstream']['backend']['decision_image_longest_edge']=1024
(base/'config.yaml').write_text(yaml.safe_dump(config,sort_keys=False))
