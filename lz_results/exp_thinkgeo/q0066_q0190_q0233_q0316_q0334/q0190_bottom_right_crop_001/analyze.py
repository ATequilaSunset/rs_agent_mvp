"""Visual comparison of fresh crop predictions against an independent inventory."""
from collections import Counter
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[3]
RUN=BASE/'run_001'
UP=RUN/'samples/thinkgeo_q0190_crop/upstream'


def read(p,default=None):
    return json.loads(p.read_text()) if p.exists() else default


def save(name,value):
    (BASE/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def iou(a,b):
    inter=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return inter/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter)


def main():
    assert (BASE/'execution_run_001.json').exists(), 'Real inference still running'
    status=read(UP/'status.json');trace=read(UP/'trace.json')
    extraction=read(UP/'extraction_results.json') or read(UP/'extraction_results.partial.json')
    objects=extraction['objects'];inventory=read(BASE/'manual_inventory.json');meta=read(BASE/'crop_metadata.json')
    pairs=sorted([(iou(m['bbox'],o['bbox']),m['id'],o['id'])
        for m in inventory['complete_or_clearly_visible_vehicles'] for o in objects],reverse=True)
    assignments={};used=set()
    for score,mid,oid in pairs:
        if score>=.3 and mid not in assignments and oid not in used:
            assignments[mid]={'object_id':oid,'approximate_iou':score};used.add(oid)
    missed=[m['id'] for m in inventory['complete_or_clearly_visible_vehicles'] if m['id'] not in assignments]
    all_pairs=[{'object_id':o['id'],'boundary_partial_iou':iou(inventory['boundary_partial_candidate']['bbox'],o['bbox'])} for o in objects if o['id'] not in used]
    before=read(BASE/'provenance/source_before.json');old=read(BASE/'provenance/historical_before.json')
    changed=[p for p,v in before.items() if sha(ROOT/p)!=v]
    old_changed=[p for p,v in old.items() if not (ROOT/p).exists() or sha(ROOT/p)!=v]
    preserve={'source_files_changed':changed,'historical_files_checked':len(old),'historical_files_changed':old_changed,
              'passed':not changed and not old_changed}
    save('preservation_checks.json',preserve)
    generations=[]
    for p in sorted(UP.glob('round_*/decision/response.json')):
        raw=read(p);audit=read(p.parent/'structured_output.json',{})
        generations.append({'path':str(p.relative_to(BASE)),'complete':raw['complete'],'grammar_terminated':audit.get('grammar_terminated'),
                            'output_tokens':len(raw['output_token_ids'])})
    steps=[]
    for r in trace['rounds']:
        d=r.get('decision',{});action=d.get('name') if d.get('action')=='call_tool' else d.get('action','invalid_output')
        steps.append({'round':r['round'],'action':action,'arguments':d.get('arguments'),'error':r.get('error'),
                      'execution':r.get('execution'),'finish_accepted':r.get('finish_accepted',False)})
    counts=dict(Counter(o['category'] for o in objects))
    summary={'sample_count':1,'condition':'manual lower-right parking crop, original question',
             'status':status,'trajectory':[s['action'] for s in steps],'object_counts':counts,
             'manual_clear_vehicles':8,'clear_vehicles_matched':len(assignments),'missed_manual_ids':missed,
             'manual_matching_method':'one-to-one greedy IoU >= 0.3 against approximate pre-result visual boxes; auxiliary inspection, not dataset AP',
             'matches':assignments,'unmatched_candidates':all_pairs,'decision_generations':generations,
             'native_validation':read(RUN/'validation.json'),'preservation':preserve,
             'offline_tests':False,'historical_response_replay':False,'downstream_model_calls':0,'answer_accuracy_scored':False}
    save('summary.json',summary);save('objects.json',objects)
    image=Image.open(BASE/'inputs/images/q0190.png').convert('RGB').resize((1140,903))
    draw=ImageDraw.Draw(image)
    for obj in objects:
        box=[x*3 for x in obj['bbox']];draw.rectangle(box,outline='#ff4040',width=3)
        draw.text((box[0],max(0,box[1]-13)),obj['id'],fill='#ff4040')
    image.save(BASE/'detections_zoom.png')
    original=Image.open(meta['source']).convert('RGB');draw=ImageDraw.Draw(original)
    draw.rectangle(meta['crop_xyxy_on_original'],outline='#00ffff',width=2)
    for obj in objects:
        box=[v+meta['crop_xyxy_on_original'][i%2] for i,v in enumerate(obj['bbox'])]
        draw.rectangle(box,outline='#ff4040',width=2);draw.text((box[0],max(0,box[1]-12)),obj['id'],fill='#ff4040')
    original.save(BASE/'detections_on_original.png')
    contacts=[];crops=sorted(UP.glob('round_*/perception/*/crop.png'));byid={o['id']:o for o in objects}
    if crops:
        sheet=Image.new('RGB',(800,200*((len(crops)+3)//4)),'#f2f2f2');draw=ImageDraw.Draw(sheet)
        for j,p in enumerate(crops):
            tile=ImageOps.contain(Image.open(p).convert('RGB'),(190,150));x=(j%4)*200;y=(j//4)*200
            sheet.paste(tile,(x+(200-tile.width)//2,y));obj=byid.get(p.parent.name,{})
            draw.text((x+5,y+155),p.parent.name,fill='black')
            label=json.dumps(obj.get('attributes',{}).get('color'),ensure_ascii=True)
            draw.text((x+5,y+170),label[:32],fill='black')
        sheet.save(BASE/'attribute_crops.png');contacts.append('attribute_crops.png')
    rows='\n'.join(f'| {s["round"]} | {s["action"]} | {json.dumps(s["arguments"],ensure_ascii=False) if s["arguments"] else "—"} | {s["error"] or ("finish 接受" if s["finish_accepted"] else s["execution"])} |' for s in steps)
    facts='\n'.join(f'| {o["id"]} | {o["category"]} | {json.dumps(o["bbox"])} | {o.get("attributes",{}).get("confidence")} | {o.get("attributes",{}).get("color")} |' for o in objects)
    review=read(BASE/'visual_review.json',{}).get('assessment','人工框匹配须结合可视化复核；候选数相同不证明无漏检。')
    question=read(UP/'request.json')['question'];zh=read(BASE/'provenance/translations.json')['thinkgeo_q0190']
    report=f'''# q0190：右下停车区切片真实测试

**本轮上游：{status['status']}；候选数：{len(objects)}；人工标记的 8 辆清晰车辆匹配 {len(assignments)}/8。**
这是新生成结果的单例检查，未做离线测试、历史响应回放或下游作答。

## 原题与输入

**Question:** {question}

**中文：**{zh}

从原图 1160×881 目视裁出 `{meta['crop_xyxy_on_original']}`，得到 380×301 输入。没有使用 GT 框选切片，没有缩放或旋转，题目原文、模型、提示词、工具默认阈值和三次取证预算保持原样。
停车区仍处于切片右下部分；模型接收未标注切片及原题，不接收人工框、参考数量或颜色答案。

![裁剪位置](crop_location.png)

![模型实际输入](inputs/images/q0190.png)

## 实际轨迹

**{' → '.join(summary['trajectory'])}**；取证机会 {status['counters']['acquisition_slots_used']}/3。

| 轮次 | 动作 | 参数 | 结果 |
|---|---|---|---|
{rows}

程序缺失证据：`{json.dumps(status['missing_evidence'],ensure_ascii=False)}`。

## 漏检与属性检查

{review}

在查看本轮预测前，已独立标记 8 辆清晰车辆，另标注原图底边局部疑似车辆 P01。人工框为目视近似框，不是数据集逐实例 GT。辅助匹配阈值 IoU≥0.3；具体匹配 `{json.dumps(assignments,ensure_ascii=False)}`，未匹配清晰车辆 `{missed}`。其余候选与 P01 的关系 `{json.dumps(all_pairs,ensure_ascii=False)}`。

![人工核对：青框为清晰车辆，橙框为底边局部候选](manual_inventory.png)

![本轮检测结果放大图；原生输入未放大](detections_zoom.png)

![按裁剪偏移映射回原图的候选](detections_on_original.png)

| 对象 | 类别 | 切片局部 bbox | 置信度 | 入库颜色 |
|---|---|---|---:|---|
{facts}

'''+('\n\n'.join(f'![实际颜色取证裁剪]({p})' for p in contacts))+'''

## 复核资料

[摘要](summary.json) · [原生状态](run_001/samples/thinkgeo_q0190_crop/upstream/status.json) · [轨迹](run_001/samples/thinkgeo_q0190_crop/upstream/trace.json) · [对象](objects.json) · [原生校验](run_001/validation.json) · [裁剪元数据](crop_metadata.json) · [独立人工标记](manual_inventory.json) · [配置](config.yaml) · [真实日志](inference_run_001.log) · [代码及历史保护检查](preservation_checks.json)

本轮保持上下游源码、工具与共享 spatial_v2 / spatial_answers_v2 校验实现不变。新图仅描述切片局部坐标，映射回原图只用于上述展示。显存前后记录：[启动前](gpu_before_run_001.json)、[结束后](gpu_after_run_001.json)。
'''
    (BASE/'report.md').write_text(report)
    print(json.dumps({k:summary[k] for k in ['status','trajectory','object_counts','clear_vehicles_matched','missed_manual_ids','preservation']},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
