"""Audit fresh q0202 evidence; no offline test or historical response replay."""
from collections import Counter
import difflib
import hashlib
import json
import math
from pathlib import Path
import shutil

from PIL import Image,ImageDraw

BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[3]
RUN=BASE/'run_001'
UP=RUN/'samples/thinkgeo_q0202/upstream'


def read(p,default=None):return json.loads(p.read_text()) if p.exists() else default
def save(name,value):
    p=BASE/name;p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    assert (BASE/'execution_run_001.json').exists(), 'Real inference has not ended'
    status=read(UP/'status.json');trace=read(UP/'trace.json');validation=read(RUN/'validation.json')
    extraction=read(UP/'extraction_results.json') or read(UP/'extraction_results.partial.json')
    objects=extraction['objects'];counts=dict(Counter(o['category'] for o in objects))
    steps=[]
    for r in trace['rounds']:
        d=r.get('decision',{});action=d.get('name') if d.get('action')=='call_tool' else d.get('action','invalid_output')
        steps.append({'round':r['round'],'action':action,'requirements':d.get('requirements'),
                      'arguments':d.get('arguments'),'error':r.get('error'),
                      'execution':r.get('execution'),'finish_accepted':r.get('finish_accepted',False)})
    before=read(BASE/'provenance/source_before.json');changed=[p for p,v in before.items() if sha(ROOT/p)!=v]
    allowed={'src/rs_agent/lae_dino.py','src/rs_agent/openrsd.py','src/rs_agent/upstream.py','prompts/planner_extraction.txt'}
    history=read(BASE/'provenance/historical_before.json')
    history_changed=[p for p,v in history.items() if not (ROOT/p).exists() or sha(ROOT/p)!=v]
    preservation={'changed_existing_files':changed,'added_files':['src/rs_agent/semantic_categories.py'],
                  'downstream_and_shared_graph_validators_unchanged':set(changed)<=allowed,
                  'legacy_categories_py_unchanged':'src/rs_agent/categories.py' not in changed,
                  'historical_files_checked':len(history),'historical_files_changed':history_changed,
                  'passed':set(changed)<=allowed and not history_changed}
    save('preservation_checks.json',preservation)
    patch=[];source_hashes={}
    for p in changed+['src/rs_agent/semantic_categories.py']:
        old=BASE/'provenance/before'/p
        patch.extend(difflib.unified_diff(old.read_text().splitlines(True) if old.exists() else [],
            (ROOT/p).read_text().splitlines(True),fromfile='before/'+p,tofile='after/'+p))
        dest=BASE/'provenance/final_source'/p;dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(ROOT/p,dest);source_hashes[p]=sha(ROOT/p)
    (BASE/'upstream_changes.patch').write_text(''.join(patch));save('provenance/final_source_sha256.json',source_hashes)
    save('objects.json',objects)
    image=Image.open(BASE/'inputs/images/q0202.png').convert('RGB');draw=ImageDraw.Draw(image)
    for o in objects:
        color='#ff3f3f' if o['category']=='truck' else '#00d4ff'
        draw.rectangle(o['bbox'],outline=color,width=3)
        x,y=o['bbox'][:2];draw.text((x,max(0,y-13)),o['id']+' '+o['category'],fill=color)
    image.save(BASE/'objects_overlay.png')
    generations=[]
    for p in sorted(UP.glob('round_*/decision/response.json')):
        response=read(p);audit=read(p.parent/'structured_output.json',{})
        generations.append({'path':str(p.relative_to(BASE)),'complete':response['complete'],
            'output_tokens':len(response['output_token_ids']),'grammar_terminated':audit.get('grammar_terminated')})
    observations=[]
    for p in sorted(UP.glob('round_*/tool/worker_request.json')):
        r=read(p);observations.append({'path':str(p.relative_to(BASE)),'raw_names':r.get('raw_names'),
            'category_mapping':r.get('category_mapping'),'parameters':r.get('parameters')})
    graph=read(RUN/'samples/thinkgeo_q0202/transition/graph.json',{})
    graph_cats=dict(Counter(o['category'] for o in graph.get('E',[])))
    diagnostic=[]
    distances={(e['source'],e['target'],e['relation']):e['value'] for e in graph.get('V',[])
               if e['relation'] in {'dist_center_px','dist_box_px'}}
    for truck in objects:
        if truck['category']!='truck':continue
        for car in objects:
            if car['category']!='car':continue
            pixels=math.dist(truck['center'],car['center'])
            point=car['center'];box=truck['bbox']
            to_box=math.hypot(max(box[0]-point[0],0,point[0]-box[2]),
                              max(box[1]-point[1],0,point[1]-box[3]))
            to_box=distances.get((car['id'],truck['id'],'dist_box_px'),to_box)
            diagnostic.append({'truck':truck['id'],'car':car['id'],'center_distance_px':pixels,
                'center_distance_m_assuming_gsd_0_3':pixels*.3,'within_20_m_center_to_center':pixels*.3<=20,
                'car_center_to_truck_bbox_px':to_box,'car_center_to_truck_bbox_m_assuming_gsd_0_3':to_box*.3,
                'within_20_m_car_center_to_truck_bbox':to_box*.3<=20})
    save('measurement_diagnostic.json',{'post_generation_only':True,'not_downstream_model_answer':True,
        'scale_assumption':'Interpret question gsd=0.3 as 0.3 m/pixel, consistent with reference; original text unchanged',
        'pairs':diagnostic})
    scores={'sample_count':1,'no_duplicate_requirement_error':not any('Duplicate requirement category' in str(s['error']) for s in steps),
        'external_tool_executed':status['counters']['external_tool_calls']>0,
        'car_and_truck_both_extracted':counts.get('car',0)>0 and counts.get('truck',0)>0,
        'upstream_completed':status['status']=='completed',
        'spatial_v2_transition_pass':bool(graph) and validation['passed'],
        'semantic_categories_preserved_in_graph':bool(graph) and graph_cats==counts}
    coarse_exercised=bool(list(UP.glob('round_*/category_resolution.json')))
    visual_review=read(BASE/'visual_review.json',{})
    if 'subtype_and_truck_extent_visual_pass' in visual_review:
        scores['subtype_and_truck_extent_visual_pass']=visual_review['subtype_and_truck_extent_visual_pass']
    summary={'status':status,'trajectory':[s['action'] for s in steps],'steps':steps,'object_counts':counts,
        'graph_category_counts':graph_cats,'new_real_generations':generations,'tool_vocabulary_audits':observations,
        'small_sample_scores':scores,'coarse_obb_adapter_exercised':coarse_exercised,
        'native_validation':validation,'visual_evidence_review':visual_review,'preservation':preservation,'offline_tests':False,
        'historical_response_replay':False,'downstream_model_calls':0}
    save('summary.json',summary)
    review=read(BASE/'visual_review.json',{}).get('assessment','候选定位与细类正确性需要结合本轮可视化核对，程序完成不代表答对。')
    q=read(BASE/'question.json')
    rows='\n'.join(f'| {s["round"]} | {s["action"]} | {json.dumps(s["arguments"],ensure_ascii=False) if s["arguments"] else "—"} | {s["error"] or ("finish 接受" if s["finish_accepted"] else s["execution"])} |' for s in steps)
    score_rows='\n'.join('| '+name+' | '+str(value)+' |' for name,value in scores.items() if name!='sample_count')
    report=f'''# q0202：车辆细类语义修复与真实重测

**本轮上游程序 {status['status']}；候选标签统计 {counts}；轨迹 {' → '.join(summary['trajectory'])}。**
归一化修复与实际检测质量分别评估。若人工车型/卡车范围复核未通过，即使程序完成，也不能认为原题正确解决；本轮未运行下游模型。

## 原题

**Question:** {q['question']}

**中文：**{q['question_zh']}

![原图](inputs/images/q0202.png)

## 改动

新增独立 semantic_categories 层，保留 car、truck、bus、small_vehicle、large_vehicle 等细类，仅统一真正同义名称和拼写。原 categories.canonical_category 的固定模型粗类行为保持原样。
上游需求、HBB 输出和 SAM3 框绑定通过 HBB 语义词表获得相同细类名，重复需求校验保持严格，不通过合并两个 vehicle 需求绕过报错。
OpenRSD 继续按已有缓存类别工作：细类不能被静默改成 vehicle；Planner 可按能力描述显式请求 vehicle 粗类几何，其来源和类别保留为 vehicle，不能满足 car/truck 细类需求，也不跨标签自动绑定几何。
Planner 提示和工具摘要已明确上述区别。下游、共享图/答案校验器、模型权重、图像、阈值和预算保持原样，继续使用 spatial_v2 / spatial_answers_v2。

## 单例真实结果（n=1）

| 检查 | 结果 |
|---|---|
{score_rows}

| 轮次 | 动作 | 参数 | 执行结果 |
|---|---|---|---|
{rows}

程序仍缺的证据：`{json.dumps(status['missing_evidence'],ensure_ascii=False)}`。

![新生成候选：car 青框、truck 红框](objects_overlay.png)

## 生成后复核

{review}

题库参考在生成后核对：真正卡车框为 [850,202,1094,324]，参考将该框向外扩展 67 像素后计数，得到 1 辆车。该口径是扩展框范围计数，并非中心到中心的 20 米圆半径；参考框、范围和数量没有传给本轮模型。

根据本轮对象中心按 GSD=0.3 米/像素做的诊断距离：`{json.dumps(diagnostic,ensure_ascii=False)}`。
同时列出 spatial_v2 已有的中心距 dist_center_px 和汽车中心到卡车框的 dist_box_px；“距卡车 20 米”的具体口径不能在本轮上游中预先强制替下游选择。
这是生成后的数值核对，没有向 Planner 传参考框、答案或历史响应，也没有调用下游模型。与历史原图失败的比较仅说明旧问题的背景，不使用旧响应替代本轮测试。

本轮是否实际触发粗类 OBB 适配分支：{coarse_exercised}。未触发的分支不计为实测通过；粗细类跨工具关联和重复候选处理没有在本轮新增策略。

## 复核资料

[摘要](summary.json) · [原生状态](run_001/samples/thinkgeo_q0202/upstream/status.json) · [轨迹](run_001/samples/thinkgeo_q0202/upstream/trace.json) · [对象与来源](objects.json) · [原生校验](run_001/validation.json) · [当前词表映射审计](run_001/samples/thinkgeo_q0202/upstream/tool_capabilities.json) · [测量核对](measurement_diagnostic.json) · [源码改动](upstream_changes.patch) · [历史和下游保护检查](preservation_checks.json) · [配置](config.yaml) · [真实日志](inference_run_001.log)
'''
    (BASE/'report.md').write_text(report)
    print(json.dumps({'scores':scores,'object_counts':counts,'trajectory':summary['trajectory'],
                      'preservation':preservation,'native_validation':validation},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
