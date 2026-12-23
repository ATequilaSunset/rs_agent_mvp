import json,csv,sys
from pathlib import Path
src=Path('/data/lz/Bench/DIOR_Spatial_each_class')
rec=json.loads((src/'graphs/inputs.jsonl').read_bytes().splitlines()[7])
assert rec['sample_id']=='dior-spatial-SR37'
ref=json.loads((src/'samples'/rec['sample_id']/'source_answer_record.json').read_text())['evidence']['harbor_ship_ids']
gt={b:d for d,boats in ref.items() for b in boats}
ns=rec['TEXT']['E'];boats={n['id']:n['bbox'] for n in ns if n['category']=='ship'};ports={n['id']:n['bbox'] for n in ns if n['category']=='harbor'}
assert sorted(gt)==sorted(boats) and len(boats)==sum(map(len,ref.values()))
def area(b):return max(0,b[2]-b[0])*max(0,b[3]-b[1])
def iou(a,b):
 x=area([max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])])
 return x/(area(a)+area(b)-x)
hits={k:[] for k in ports};records=[]
for k,a in boats.items():
 r={p:iou(a,b) for p,b in ports.items()}
 print(k,a,gt[k],{p:round(x,6) for p,x in r.items() if x>0})
 records.append(dict(ship=k,draft_berth=gt[k],**r))
 for p,x in r.items():
  if x>0:hits[p].append(k)
print(ref,hits)
if len(sys.argv)>1:
 with open(sys.argv[1],'w') as f:
  w=csv.DictWriter(f,fieldnames=records[0]);w.writeheader();w.writerows(records)
