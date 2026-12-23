"""Read only freshly generated artifacts. Reference boxes are for reporting only."""
import json
import sys
from pathlib import Path
from collections import Counter

base = Path(__file__).resolve().parent
run = base / sys.argv[1]
def read(path):
    return json.loads(path.read_text())
def overlap(a,b):
    return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
def area(box):
    return (box[2]-box[0])*(box[3]-box[1])
def iou(a,b):
    common = overlap(a,b)
    return round(common/(area(a)+area(b)-common),4)
def cover(a,b):
    return round(overlap(a,b)/area(b),4)
# ThinkGeo reference regions from the question bank, never supplied to the planner.
regions = {"0405":[[459,236,535,285]],"0190":[[664,737,860,880]],
           "0058":[[279,261,297,277],[221,75,247,95],[246,52,263,71]]}
inventory, = base.parent.glob("q0066_*/q0190_bottom_right_crop_001/manual_inventory.json")
marked = [[v+shift for v,shift in zip(o['bbox'],(500,580,500,580))]
          for o in read(inventory)['complete_or_clearly_visible_vehicles']]
summary = {}
for n,refs in regions.items():
    path = run/'samples'/('thinkgeo_q'+n)/'upstream'
    if not (path/'status.json').exists():
        continue
    status = read(path/'status.json')
    trace = read(path/'trace.json')['rounds']
    facts = read(path/('extraction_results.json' if status['status']=='completed' else 'extraction_results.partial.json'))
    items = facts['objects']
    category = 'airplane' if n=='0405' else 'vehicle'
    boxes = [o for o in items if o['category']==category]
    samples = marked if n=='0190' else refs
    matches,assigned = {},set()
    pairs = sorted([(iou(o['bbox'],ref),idx,o['id']) for idx,ref in enumerate(samples) for o in boxes],reverse=True)
    for score,idx,oid in pairs:
        if idx not in matches and oid not in assigned and score >= (.30 if n=='0190' else .50):
            matches[idx] = [oid,score]
            assigned.add(oid)
    rounds=[]
    for entry in trace:
        folder=path/f"round_{entry['round']:02d}"
        decision=entry.get('decision',{})
        req=folder/'decision/request.json'
        resp=folder/'decision/response.json'
        a=read(req) if req.exists() else {}
        b=read(resp) if resp.exists() else {}
        x=dict(round=entry['round'],action=decision.get('name') or decision.get('action','invalid'),
               args=decision.get('arguments'),reason=decision.get('reason'),error=entry.get('error'),
               thinking=a.get('enable_thinking'),thinking_tokens=b.get('thinking_tokens'),
               complete=b.get('complete'),image_count=a.get('tensor_shapes',{}).get('image_grid_thw',[0])[0])
        if r_error:=entry.get('error'):
            progress=folder/'decision/progress.json'
            if 'did not terminate thinking' in r_error and progress.exists():
                x['thinking_tokens']=read(progress)['generated_tokens']
                x['thinking_closed']=False
        if 'view' in entry:
            v=entry['view']
            x.update(roi=v['original_xyxy'],zoom_size=[v['width'],v['height']],
                     region_coverage=[cover(v['original_xyxy'],r) for r in refs])
        for obs in (folder/'observation.json',folder/'perception/observation.json'):
            if obs.exists():
                src=read(obs)
                x.update(counts=dict(Counter(o['category'] for o in src['detections'])),
                         local='zoom_view' in src)
        rounds.append(x)
    summary[n]=dict(status=status['status'],failure=status['failure'],rounds=rounds,
          counters=status['counters'],references=refs,match_boxes=samples,matches=matches,
          best_iou_per_reference=[max((iou(o['bbox'],ref) for o in boxes),default=0) for ref in samples],candidate_count=len(boxes),all_categories=dict(Counter(o['category'] for o in items)),
          candidates=[dict(id=o['id'],bbox=o['bbox'],attributes=o['attributes']) for o in boxes])
(base/(run.name+'_review.json')).write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
