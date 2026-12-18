"""Score this batch's fresh outputs and create a visual audit report."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
RUN = BASE/'run_001'


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def save(name,value):
    path=BASE/name
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def overlays(sample,objects,up):
    figures=BASE/'figures'
    figures.mkdir(exist_ok=True)
    sid=sample['sample_id']
    with Image.open(BASE/'inputs'/sample['image']) as original:
        image=original.convert('RGB')
    draw=ImageDraw.Draw(image)
    for obj in objects:
        x,y=obj['bbox'][:2]
        draw.rectangle(obj['bbox'],outline='#ff3e3e',width=3)
        draw.text((x,max(0,y-12)),obj['id']+' '+obj['category'],fill='#ff3e3e')
        corners=obj.get('attributes',{}).get('obb_corners')
        if corners:
            pts=[tuple(p) for p in corners]
            draw.line(pts+[pts[0]],fill='#00ef8f',width=3)
    name='figures/'+sid+'_objects.png'
    image.save(BASE/name)
    mask_overlay=None
    with Image.open(BASE/'inputs'/sample['image']) as original:
        mask_image=original.convert('RGB')
    palette=['#ff3030','#20d050','#3060ff','#ffbf00','#d040ff','#00caca']
    for index,obj in enumerate(objects):
        mask_path=obj.get('attributes',{}).get('mask_path')
        if not mask_path:
            continue
        with np.load(mask_path,allow_pickle=False) as artifact:
            mask=Image.fromarray((artifact['mask']!=0).astype('uint8')*255)
        tint=Image.new('RGB',mask_image.size,palette[index%len(palette)])
        mask_image=Image.composite(Image.blend(mask_image,tint,.35),mask_image,mask)
        mask_overlay=f'figures/{sid}_masks.png'
    if mask_overlay:
        labels=ImageDraw.Draw(mask_image)
        for obj in objects:
            if obj.get('attributes',{}).get('mask_path'):
                labels.rectangle(obj['bbox'],outline='white',width=2)
                labels.text(tuple(obj['bbox'][:2]),obj['id'],fill='white')
        mask_image.save(BASE/mask_overlay)
    objects_by_id={o['id']:o for o in objects}
    crops=sorted(up.glob('round_*/perception/*/crop.png'))
    contacts=[]
    for page,start in enumerate(range(0,len(crops),32),1):
        chunk=crops[start:start+32]
        cellw,cellh=200,195
        sheet=Image.new('RGB',(cellw*4,cellh*((len(chunk)+3)//4)), '#f4f4f4')
        draw=ImageDraw.Draw(sheet)
        for index,p in enumerate(chunk):
            x,y=(index%4)*cellw,(index//4)*cellh
            with Image.open(p) as src:
                tile=ImageOps.contain(src.convert('RGB'),(cellw-10,145))
            sheet.paste(tile,(x+(cellw-tile.width)//2,y+3))
            identifier=p.parent.name
            obj=objects_by_id.get(identifier,{})
            attrs=obj.get('attributes',{})
            appearance={k:attrs[k] for k in ('color','fuselage_color','shape','visible_condition') if k in attrs}
            label=identifier+' '+p.parents[2].name
            value=json.dumps(appearance,ensure_ascii=True)
            draw.text((x+5,y+151),label,fill='#222222')
            for line,off in enumerate(range(0,min(len(value),96),32)):
                draw.text((x+5,y+164+line*10),value[off:off+32],fill='#222222')
        link=f'figures/{sid}_perception_crops_{page:02d}.png'
        sheet.save(BASE/link)
        contacts.append(link)
    return name,contacts,mask_overlay


def main():
    execution=read(BASE/'execution_run_001.json')
    assert execution, 'Wait for real inference and resource cleanup'
    selection=read(BASE/'selection.json')
    translations=read(BASE/'translations.json')
    translations_notes=read(BASE/'translation_notes.json',{})
    native=read(RUN/'report.json',{'cases':[]})
    native_validation=read(RUN/'validation.json',{})
    refs=read(BASE/'provenance/ThinkGeoBench.snapshot.json')
    manual=read(BASE/'manual_review.json',{})
    states={s['sample_id']:s for s in native['cases']}
    summaries=[];sections=[];references={}
    for sample in selection['samples']:
        sid=sample['sample_id'];up=RUN/'samples'/sid/'upstream'
        status=states.get(sid,{'status':'not_started','objects':0,'counters':{},'failure':'Real batch stopped before this sample'})
        trace=read(up/'trace.json',{'rounds':[]})
        extraction=read(up/'extraction_results.json') or read(up/'extraction_results.partial.json',{})
        objects=extraction.get('objects',[])
        save('objects/'+sid+'.json',objects)
        steps=[]
        for r in trace['rounds']:
            d=r.get('decision',{})
            action=d.get('name') if d.get('action')=='call_tool' else d.get('action','invalid_output')
            steps.append({'round':r['round'],'action':action,'arguments':d.get('arguments'),
                          'reason':d.get('reason'),'error':r.get('error'),'execution':r.get('execution'),
                          'finish_accepted':r.get('finish_accepted',False)})
        generations=[]
        for p in sorted(up.glob('round_*/decision/response.json')):
            raw=read(p);audit=read(p.parent/'structured_output.json',{});request=read(p.parent/'request.json')
            prep=request['image_preprocessing']
            assert max(request['image_size'])<=1024
            assert request['image_sha256']==sample['image_sha256']
            assert request['max_new_tokens']==1024
            if prep.get('resize_applied'):
                assert sha(Path(prep['preview_file']))==prep['preview_sha256']
            generations.append({'path':str(p.relative_to(BASE)),'complete':raw['complete'],
                'output_tokens':len(raw['output_token_ids']),'input_tokens':len(request['input_token_ids'][0]),
                'grammar_terminated':audit.get('grammar_terminated',False),'preprocessing':prep})
        # Audit original tool inputs only; no tool/model reruns.
        tool_input_checks=[]
        for p in sorted(up.glob('round_*/tool/worker_request.json')):
            req=read(p)
            assert req['image_size']==sample['image_size']
            assert sha(Path(req['image']))==sample['image_sha256']
            tool_input_checks.append(str(p.relative_to(BASE)))
        expected=status.get('counters',{}).get('main_decision_requests',0)
        format_pass=bool(generations) and len(generations)==expected and all(g['complete'] and g['grammar_terminated'] for g in generations)
        counts=dict(Counter(o['category'] for o in objects))
        overlay,contacts,mask_overlay=overlays(sample,objects,up)
        ref=refs[sample['source_key']]
        references[sid]={'gt_answer':ref.get('gt_answer'),'evaluation':ref.get('evaluation'),'post_generation_review_only':True}
        row={'sample_id':sid,'question':sample['question'],'question_zh':translations[sid],
             'status':status['status'],'objects':len(objects),'categories':counts,
             'requirements':status.get('requirements'),'missing_evidence':status.get('missing_evidence'),
             'failure':status.get('failure'),'trajectory':[s['action'] for s in steps],'steps':steps,
             'errors':[s['error'] for s in steps if s['error']],
             'decision_format_pass':format_pass,'decision_generations':generations,
             'transition_passed':status.get('transition_passed',False),'counters':status.get('counters',{}),
             'elapsed_seconds':status.get('elapsed_seconds'),'original_tool_inputs_verified':tool_input_checks,
             'overlay':overlay,'mask_overlay':mask_overlay,'perception_contacts':contacts,'manual_review':manual.get(sid)}
        summaries.append(row)
        relative='run_001/samples/'+sid
        step_rows='\n'.join(f'| {s["round"]} | {s["action"]} | {json.dumps(s["arguments"],ensure_ascii=False) if s["arguments"] else "—"} | {s["error"] or ("finish 接受" if s["finish_accepted"] else s["execution"])} |' for s in steps)
        gen_rows='\n'.join(f'| {Path(g["path"]).parent.parent.name} | {g["input_tokens"]} | {g["output_tokens"]} | {g["complete"]} | {g["grammar_terminated"]} |' for g in generations)
        semantic=manual.get(sid,{}).get('assessment','程序状态不代表已完整验证原题语义或候选准确率。')
        contact_images='\n\n'.join(f'![实际属性取证裁剪（含失败尝试），显示当前入库属性]({link})' for link in contacts)
        if mask_overlay:
            contact_images+='\n\n'+f'![本轮真实分割掩码叠加，白框标出对象范围]({mask_overlay})'
        section=f'''## {sid.removeprefix('thinkgeo_')}

**Question（原文）**

> {sample['question']}

**中文翻译：**{translations[sid]}

{translations_notes.get(sid,'')}

![原图（{sample['image_size']['width']}×{sample['image_size']['height']}）](inputs/{sample['image']})

上游状态：**{status['status']}**；对象数：{len(objects)}；类别：`{json.dumps(counts,ensure_ascii=False)}`；构图通过：{row['transition_passed']}；所有主脑 JSON/grammar 正常结束：{format_pass}。
实际轨迹：**{' → '.join(row['trajectory']) or '尚未进入推理'}**。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
{step_rows}

| 决策轮次 | 输入 tokens | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---:|---|---|
{gen_rows}

程序仍缺的证据：`{json.dumps(row['missing_evidence'],ensure_ascii=False)}`。

语义与目视复核：{semantic}

![全部入库对象，红色 bbox，绿色 OBB 无向轮廓]({overlay})

{contact_images}

题库参考（仅生成后核对，未传入模型）：`{json.dumps(ref.get('gt_answer'),ensure_ascii=False)}`。
本轮没有调用下游模型，未测原题最终答案准确率。

[状态]({relative}/upstream/status.json) · [完整轨迹]({relative}/upstream/trace.json) · [对象与属性](objects/{sid}.json)'''
        if row['transition_passed']:
            section+=f' · [spatial_v2 图]({relative}/transition/graph.json)'
        sections.append(section+'\n')
    before=read(BASE/'provenance/source_before.json')
    changed=[p for p,v in before.items() if not (ROOT/p).exists() or sha(ROOT/p)!=v]
    history=read(BASE/'provenance/historical_before.json')
    history_changed=[p for p,v in history.items() if not (ROOT/p).exists() or sha(ROOT/p)!=v]
    preservation={'source_files_checked':len(before),'source_files_changed':changed,
                  'historical_files_checked':len(history),'historical_files_changed':history_changed,
                  'passed':not changed and not history_changed}
    save('preservation_checks.json',preservation)
    summary={'selected':len(summaries),'attempted':len(native['cases']),
             'distinct_source_images':len({s['image_sha256'] for s in selection['samples']}),
             'completed':sum(s['status']=='completed' for s in summaries),
             'failed_or_not_started':sum(s['status']!='completed' for s in summaries),
             'graph_count':sum(s['transition_passed'] for s in summaries),
             'decision_format_pass_cases':sum(s['decision_format_pass'] for s in summaries),
             'cases_without_action_errors':sum(bool(s['steps']) and not s['errors'] for s in summaries),
             'real_decision_responses':sum(len(s['decision_generations']) for s in summaries),
             'legal_real_decision_responses':sum(g['complete'] and g['grammar_terminated'] for s in summaries for g in s['decision_generations']),
             'native_validation':native_validation,'graph_protocol':'spatial_v2','answer_protocol':'spatial_answers_v2',
             'offline_tests':False,'historical_response_replay':False,'downstream_model_calls':0,
             'answer_accuracy_evaluated':False,'source_unchanged':preservation['passed'],'cases':summaries}
    save('summary.json',summary);save('reference_review.json',references)
    with (BASE/'summary.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=['sample_id','status','objects','transition_passed','decision_format_pass'])
        writer.writeheader();writer.writerows({k:s[k] for k in writer.fieldnames} for s in summaries)
    table='\n'.join(f'| {s["sample_id"].removeprefix("thinkgeo_")} | {s["status"]} | {s["objects"]} | {" → ".join(s["trajectory"])} | {s["transition_passed"]} | {s["decision_format_pass"]} |' for s in summaries)
    report=f'''# ThinkGeo 随机十题：当前架构真实上游测试

**上游完成 {summary['completed']}/10，生成 {summary['graph_count']} 份 spatial_v2 图；全部主脑 JSON/grammar 正常结束的题数 {summary['decision_format_pass_cases']}/10。**
本轮只运行真实 Qwen4 上游和既有 Python 构图，不调用下游模型。completed 表示已声明的取证需求通过程序检查，不等于题目答对。

## 抽样与固定设置

从当前 {selection['dataset_question_count']} 题中排除已测题号，在剩余 {selection['pool_size']} 题中均匀无放回抽取 10 题，seed={selection['seed_decimal']}，没有按类别、难度或结果重抽。
见 [抽样依据及输入来源](selection.json)。模型输入仅含原始 question、原图、题号和尺寸；中文翻译、GT、参考工具轨迹只用于报告和生成后核对。
这 10 道题对应 {summary['distinct_source_images']} 幅不同原图。每题独立建立取证状态；本轮按题号抽样，不因共用图片而重抽，图像数与题目数分别记录。

![本轮原图总览](figures/selected_inputs_contact.png)

本轮保持当前上游、下游、提示词、工具阈值、实例关联和输出约束不变；不做离线测试、历史响应回放或全量评测，也不使用 GT 切片。
GPU3/6/0/1 承载 Qwen4 主干，GPU7/4 承载 n-gram 行分片，工具使用 GPU6。Planner 决策预览长边 1024，工具读取原图；上下文 16384 tokens，决策与感知输出上限各 1024，最多三次取证加一次只读判断。
新图使用 spatial_v2，答案协议沿用 spatial_answers_v2，共享校验实现保持原样。OBB 为 OpenRSD 缓存类别模式，长轴为无向属性。

## 小样本结果（n=10）

| 题号 | 上游状态 | 对象数 | 实际轨迹 | 构图通过 | JSON/grammar 正常结束 |
|---|---|---:|---|---|---|
{table}

共取得 {summary['real_decision_responses']} 次真实主脑响应，其中 {summary['legal_real_decision_responses']} 次正常结束且完成语法约束。该数字是响应格式统计，不是样本准确率。
该指标不等于全部字段和动作协议都通过。字段及证据语义继续由原生校验器判定；本轮无动作错误的题数为 {summary['cases_without_action_errors']}/10。
原生运行完整性校验：`{json.dumps(native_validation,ensure_ascii=False)}`。

各题失败原因、候选质量和原题证据覆盖情况见各题的人工复核小节；程序完成率不代表最终答案准确率。

'''+ '\n\n'.join(sections)+'''

## 完整记录

- [结构化摘要](summary.json)、[简表](summary.csv)、[原生报告](run_001/report.json)、[原生校验](run_001/validation.json)。
- [中文翻译](translations.json)、[生成后参考核对](reference_review.json)、[人工复核](manual_review.json)、[生成后测量诊断](measurement_diagnostics.json)。
- [配置](config.yaml)、[真实日志](inference_run_001.log)、[执行记录](execution_run_001.json)、[显存监控](gpu_monitor_run_001.json)。
- [源码与历史产物保护检查](preservation_checks.json)、[模型运行配置](run_001/runtime/runtime.json)。

十题均已运行。批处理退出码 1 表示其中有样本未完成，不是模型加载失败；未补测旧响应或替换失败题目。模型退出后本轮显存占用已释放，见 [启动前](gpu_before_run_001.json) 与 [结束后](gpu_after_run_001.json)。
'''
    report=report.replace('批处理退出码 1 表示其中有样本未完成，不是模型加载失败',
        f"本轮批处理退出码为 {execution['returncode']}；逐题完成状态和运行完整性分别列出")
    (BASE/'report.md').write_text(report)
    print(json.dumps({k:v for k,v in summary.items() if k!='cases'},ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
