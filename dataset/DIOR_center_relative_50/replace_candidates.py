"""Replace visually doubtful curation candidates while retaining accepted cases."""
import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
from datetime import datetime,timezone
from pathlib import Path

sys.dont_write_bytecode=True
OUT=Path(__file__).resolve().parent


def read(path):return json.loads(Path(path).read_text())
def save(path,d):Path(path).write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('image_ids',nargs='+');parser.add_argument('--replacement-image');parser.add_argument('--materialize',action='store_true');args=parser.parse_args()
    if args.replacement_image:assert len(args.image_ids)==1
    old_plan=read(OUT/'curation/sample_plan.json')
    if not (OUT/'curation/initial_sample_plan.json').exists():save(OUT/'curation/initial_sample_plan.json',old_plan)
    history=read(OUT/'curation/replacements.json') if (OUT/'curation/replacements.json').exists() else []
    banned={r['removed_image_id'] for r in history}|set(args.image_ids)
    reports={}
    for f in (OUT/'curation').glob('ai_visual_review_*.json'):
        data=read(f)
        report_rows=data.get('rows',data.get('records',data.get('cases',[])))
        if not report_rows and data.get('image_id') and data.get('status'):report_rows=[data]
        for row in report_rows:reports[row['image_id']]=row
    for image_id in args.image_ids:
        assert image_id in reports and reports[image_id].get('status',reports[image_id].get('decision'))!='pass',image_id
    proposals=[json.loads(line) for line in Path('/tmp/center50_proposals.jsonl').read_text().splitlines()]
    scenes={s['image_id']:s for s in (json.loads(line) for line in Path('/tmp/center50_scene_pool.jsonl').read_text().splitlines())}
    used={i['task']['image_id'] for i in old_plan};new_ids=[]
    keep=['target_category','direction','task_type','rank','top_k','same_category','complexity']
    for index,item in enumerate(old_plan):
        task=item['task'];image_id=task['image_id']
        if image_id not in args.image_ids:continue
        options=[p for p in proposals if p['image_id'] not in used|banned and all(p[k]==task[k] for k in keep)]
        relaxed=[]
        if not options:
            relaxed=['complexity']
            options=[p for p in proposals if p['image_id'] not in used|banned and all(p[k]==task[k] for k in keep if k!='complexity')]
        if args.replacement_image:options=[p for p in options if p['image_id']==args.replacement_image]
        assert options,('No same-task/class/direction/rank/k/reference-type alternative',image_id)
        options.sort(key=lambda p:(-p['quality_score'],p['proposal_id']))
        replacement=options[0];new_id=replacement['image_id'];new_ids.append(new_id);used.add(new_id)
        old_sample=OUT/'samples'/('dior-center-'+image_id)
        if old_sample.exists():
            shutil.copy2(old_sample/'review.png',OUT/'curation'/f'rejected_{image_id}_review.png')
            shutil.copy2(old_sample/'center_geometry.png',OUT/'curation'/f'rejected_{image_id}_geometry.png')
        record={'changed_at_utc':datetime.now(timezone.utc).isoformat(),'sequence':index+1,
                'removed_image_id':image_id,'replacement_image_id':new_id,
                'review_status':reports[image_id].get('status',reports[image_id].get('decision')),
                'review_reason':reports[image_id].get('reason'),
                'removed_task':task,'replacement_task':replacement,
                'unchanged_strata':[k for k in keep if k not in relaxed],
                'relaxed_strata':relaxed,'reason_for_relaxation':'Visual reliability takes precedence over the initial object-count stratum quota.' if relaxed else None,
                'selected_by_model_results':False,'inference_performed':False,
                'removed_evidence':f'curation/rejected_{image_id}_review.png'}
        history.append(record)
        old_plan[index]={'task':replacement,'scene':scenes[new_id]}
        if old_sample.exists():shutil.rmtree(old_sample)
    assert len(old_plan)==50 and len({i['task']['image_id'] for i in old_plan})==50
    save(OUT/'curation/sample_plan.json',old_plan);save(OUT/'curation/replacements.json',history)
    selection=read(OUT/'curation/selection_algorithm.json');selection['visual_curation_replacements']=history;selection['final_unique_image_count']=50
    save(OUT/'curation/selection_algorithm.json',selection)
    print(json.dumps({'replacements':[{k:r[k] for k in ['removed_image_id','replacement_image_id','relaxed_strata']} for r in history],'new_image_ids':new_ids},ensure_ascii=False),flush=True)
    if args.materialize:subprocess.run([sys.executable,str(OUT/'materialize.py'),'--render-images',','.join(new_ids)],check=True)


if __name__=='__main__':main()
