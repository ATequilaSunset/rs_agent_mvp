"""Apply the approved 21628 replacement and 18351 clarification in place."""
import hashlib
import json
import math
import subprocess
import sys
from datetime import datetime,timezone
from pathlib import Path

sys.dont_write_bytecode=True
OUT=Path(__file__).resolve().parent


def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def save(path,value):Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    revision_path=OUT/'curation/user_revisions.json'
    if revision_path.exists():raise FileExistsError('Approved feedback is already recorded; do not apply twice.')
    plan=read(OUT/'curation/sample_plan.json')
    selected={item['task']['image_id']:item for item in plan}
    assert '21628' in selected and '15624' not in selected
    old18351=json.loads(json.dumps(selected['18351']['task']))
    task=selected['18351']['task'];scene=selected['18351']['scene'];by_id={n['id']:n for n in scene['nodes']}
    original_question=read(OUT/'samples/dior-center-18351/question.json')['question']
    new_question='找到图中最上方那艘船右下方、距离这艘船最远的两辆车。'
    now=datetime.now(timezone.utc).isoformat()
    inspected=[]
    for image_id in ['21628','18351']:
        sample=OUT/'samples'/('dior-center-'+image_id)
        inspected.append({'image_id':image_id,'viewed_files':{name:sha(sample/name) for name in ['original.jpg','review.png','center_geometry.png','annotation.xml']}})
    save(OUT/'curation/ai_visual_review_user_feedback_001.json',{
        'reviewer':'AI reinspection following explicit user feedback; not a claim of human approval for all 50 tasks',
        'created_at_utc':now,'rows':[
            {'image_id':'21628','status':'reject','reason':'复核确认上排o004/o005/o006为半场练习区，下排o001/o002/o003为完整双篮球场；同一目标类混用半场/整场计数粒度，撤回此前pass，按用户授权替换。','inspected':inspected[0]},
            {'image_id':'18351','status':'needs_revision','reason':'用户要求明确方向与距离指代，below改right_below；三个合格车均在右下，原答案集合/顺序保留。新问句和新图需重新核验。','inspected':inspected[1]}],
        'source_images_XML_edited':False,'LLM_inference_performed':False})
    ref=by_id[task['reference_id']];candidates=[by_id[nid] for nid in task['candidate_ids']]
    deltas={n['id']:[n['center'][0]-ref['center'][0],n['center'][1]-ref['center'][1]] for n in candidates}
    eligible=[n for n in candidates if deltas[n['id']][0]>0 and deltas[n['id']][1]>0]
    ranked=sorted(eligible,key=lambda n:math.dist(n['center'],ref['center']),reverse=True)
    answer_ids=[n['id'] for n in ranked[:2]]
    assert [n['id'] for n in eligible]==task['eligible_ids'] and answer_ids==task['answer_ids']==['o006','o005']
    all_axis_margin=min(abs(v) for delta in deltas.values() for v in delta)
    eligible_margin=min(min(deltas[n['id']]) for n in eligible)
    decision_margins=[]
    for delta in deltas.values():
        decision_margins.append(min(delta) if all(v>0 for v in delta) else max(-v for v in delta if v<=0))
    assert all_axis_margin==0 and eligible_margin==39 and min(decision_margins)==39
    task['source_proposal_id']=task['proposal_id']
    task['direction']='right_below';task['question_override']=new_question;task['question_revision']=1
    task['previous_minimum_axis_margin_px']=task['minimum_axis_margin_px'];task['minimum_axis_margin_px']=all_axis_margin
    task['all_candidate_axis_margin_px']=all_axis_margin;task['eligible_axis_margin_px']=eligible_margin
    task['minimum_decision_margin_px']=min(decision_margins)
    task['quality_gate_exception']={'reason':'用户要求把下方明确为右下方。o003与船中心同x，但其y位于参照上方133.5px，不可能成为右下候选；全轴最小差0不表示本题分类歧义。','all_axis_filter_is_curation_only':True,'eligible_margin_px':39,'classification_decision_margin_px':39}
    task['quality_score_original']=task['quality_score']
    min_side=min(n['min_bbox_side_px'] for n in candidates+[ref])
    task['quality_score']=min(all_axis_margin,80)/40+min(min_side,100)/50+min(task['reference_extremum_gap_px'] or 100,100)/100+min(task['cutoff_gap_px'],150)/150
    task['user_revision']={'changed_at_utc':now,'previous_question':original_question,'question':new_question,'previous_direction':'below','direction':'right_below','answer_unchanged':True,'reference_unchanged':True,'image_XML_unchanged':True,'instruction':'按用户确认的建议明确右下方与距离这艘船。'}
    task['proposal_id']=hashlib.sha256(json.dumps({k:v for k,v in task.items() if k!='proposal_id'},sort_keys=True,separators=(',',':')).encode()).hexdigest()[:20]
    protected={}
    keep_files=['original.jpg','annotation.xml','all_xml_objects.json','TEXT.json','full_TEXT.json','question.json','answer.json','task.json','gt_annotations.png','review.png','center_geometry.png']
    for image_id,item in selected.items():
        if image_id in ['21628','18351']:continue
        base=OUT/'samples'/('dior-center-'+image_id)
        for name in keep_files:protected[str((base/name).relative_to(OUT))]=sha(base/name)
    unchanged18351={name:sha(OUT/'samples/dior-center-18351'/name) for name in ['original.jpg','annotation.xml','all_xml_objects.json','TEXT.json','full_TEXT.json','gt_annotations.png']}
    save(OUT/'curation/user_revision_001_before.json',{'created_at_utc':now,'manifest_before_sha256':sha(OUT/'manifest.json'),
        'previous_18351_task':old18351,'previous_21628_task':selected['21628']['task'],
        'other_48_protected_files':protected,'18351_unchanged_files':unchanged18351,
        '18351_original_answer':read(OUT/'samples/dior-center-18351/answer.json')['answer']})
    save(OUT/'curation/sample_plan.json',plan)
    revision={'dataset_version':'1.0.1','data_revision':1,'changed_at_utc':now,
        'user_instruction':'进行修改，在这个文件夹下改就行','replaced':{'removed_image_id':'21628','replacement_image_id':'15624','reason':'半场和整场实例计数口径不一致，换为粒度统一的8个完整双篮球场。'},
        'question_edits':[task['user_revision']],
        'direction_count_changes':{'below':{'before':6,'after':5},'right_below':{'before':7,'after':8}},
        'model_inference_performed':False,'canonical_image_XML_modified':False,
        'readme_note':'本目录原地修订为数据版本1.0.1：21628因半场/整场计数粒度混用移出，补入15624（8个完整双篮球场）；18351明确为“找到图中最上方那艘船右下方、距离这艘船最远的两辆车。”并同步below→right_below，答案仍为o006、o005。方向分布更新为下方5、右下方8，其他方向不变；其余48题保留。18351全候选绝对轴差为0（上方被排除车o003与船同x），合格集合及完整判定最小间隔均39px，作为人工指定问法修订记录，而不隐瞒原初筛门槛例外。'}
    save(revision_path,revision)
    algorithm=read(OUT/'curation/selection_algorithm.json');algorithm['user_revision']=revision
    save(OUT/'curation/selection_algorithm.json',algorithm)
    subprocess.run([sys.executable,str(OUT/'replace_candidates.py'),'21628','--replacement-image','15624'],check=True)
    subprocess.run([sys.executable,str(OUT/'materialize.py'),'--render-images','15624,18351'],check=True)
    with_csv=OUT/'review_checklist.csv'
    import csv
    with with_csv.open(encoding='utf-8-sig',newline='') as f:reader=csv.DictReader(f);headers=reader.fieldnames;csvrows=list(reader)
    for row in csvrows:
        if row['图号']=='18351':
            note='按用户意见明确右下方及距离这艘船；方向、规则已同步，答案不变。'
            row['备注']=(row['备注']+'；'+note) if row['备注'] else note
    with with_csv.open('w',encoding='utf-8-sig',newline='') as f:writer=csv.DictWriter(f,fieldnames=headers);writer.writeheader();writer.writerows(csvrows)
    assert all(sha(OUT/path)==expected for path,expected in protected.items())
    assert all(sha(OUT/'samples/dior-center-18351'/name)==expected for name,expected in unchanged18351.items())
    save(OUT/'curation/user_revision_001_validation.json',{'other_48_data_files_unchanged':True,'protected_file_count':len(protected),'18351_source_E_V_and_annotation_image_unchanged':True,'case_count':50,'question_and_rules_updated_in_place':True,'formal_visual_recheck':'pending','independent_validation':'pending','LLM_inference_performed':False})
    print('Approved edits applied in place; pending independent validation and two visual rechecks.',flush=True)


if __name__=='__main__':main()
