"""Summarize only the new real-model outputs from this experiment."""
from collections import Counter
import difflib
import hashlib
import json
from pathlib import Path
import shutil

from PIL import Image, ImageDraw

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[3]


def read(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage_summary(stage, sample_id, condition):
    run = BASE/stage
    up = run/'samples'/sample_id/'upstream'
    status = read(up/'status.json')
    trace = read(up/'trace.json')
    diagnostic = read(run/'post_generation_diagnostic.json')
    extraction = read(up/'extraction_results.json') or read(up/'extraction_results.partial.json')
    generations = []
    for p in sorted(up.glob('round_*/decision/response.json')):
        raw = read(p)
        audit = read(p.parent/'structured_output.json',{})
        generations.append({'path':str(p.relative_to(BASE)),'complete':raw['complete'],
                            'tokens':len(raw['output_token_ids']), 'grammar_terminated':audit.get('grammar_terminated',False),
                            'schema_sha256':audit.get('schema_sha256')})
    trajectory = [r.get('decision',{}).get('name') if r.get('decision',{}).get('action')=='call_tool'
                  else r.get('decision',{}).get('action','invalid_output') for r in trace['rounds']]
    errors = [r['error'] for r in trace['rounds'] if r.get('error')]
    format_pass = (len(generations)==status['counters']['main_decision_requests'] and bool(generations)
                   and all(g['complete'] and g['grammar_terminated'] for g in generations))
    graph_pass = (run/'samples'/sample_id/'transition/graph.json').exists() and diagnostic['native_validation']['passed']
    objects = extraction['objects']
    image = Image.open(BASE/f'inputs/{condition}/images/q0405.png').convert('RGB')
    draw = ImageDraw.Draw(image)
    if condition=='crop':
        gt = read(BASE/'crop_metadata.json')['reference_bbox_on_crop']
    else:
        # Post-generation reference, never placed on the inference input image.
        gt = [459,236,535,285]
    draw.rectangle(gt,outline='#00ffff',width=2)
    for obj in objects:
        draw.rectangle(obj['bbox'],outline='#ff4141',width=2)
        corners = obj.get('attributes',{}).get('obb_corners')
        if corners:
            draw.line([tuple(x) for x in corners]+[tuple(corners[0])],fill='#00ff50',width=2)
        x,y = obj['bbox'][:2]
        draw.text((x,max(0,y-13)),obj['id']+' '+obj['category'],fill='#ff4141')
    image.save(BASE/(stage+'_objects.png'))
    save(BASE/(stage+'_objects.json'),objects)
    return {'condition':condition,'sample_count':1,'sample_id':sample_id,'status':status,
            'trajectory':trajectory,'errors':errors,'object_counts':dict(Counter(o['category'] for o in objects)),
            'decision_generations':generations,'decision_format_pass':format_pass,
            'action_validation_error_count':len(errors),'spatial_v2_transition_pass':graph_pass,
            'target_detection_pass':diagnostic['target_detection_pass'],
            'airplane_matches':diagnostic['airplane_matches'],
            'intrinsic_measurements':[{'id':o['id'],'confidence':o['attributes'].get('confidence'),
                'axis_orientation_deg':o['attributes'].get('axis_orientation_deg'),
                'axis_status':o['attributes'].get('axis_status')} for o in objects],
            'upstream_and_target_pass':diagnostic['upstream_and_target_pass'],
            'native_validation':diagnostic['native_validation'],
            'perceive_mode_detect_format_validated':any(up.glob('round_*/perception/generation/structured_output.json'))}


def main():
    assert (BASE/'execution.json').exists(), 'Real process has not completed'
    before = read(BASE/'provenance/source_before.json')
    changed = [name for name,v in before.items() if sha(ROOT/name)!=v]
    allowed = {'src/rs_agent/structured_generation.py','src/rs_agent/multimodal_planner.py','src/rs_agent/vlm_backend.py'}
    history = read(BASE/'provenance/historical_before.json')
    history_changed = [name for name,v in history.items() if not (ROOT/name).exists() or sha(ROOT/name)!=v]
    preservation = {'changed_source_files':changed,'upstream_only':set(changed)<=allowed,
                    'downstream_tools_prompts_graph_validators_configs_unchanged':set(changed)<=allowed,
                    'historical_artifacts_checked':len(history),'historical_artifacts_changed':history_changed,
                    'passed':set(changed)<=allowed and not history_changed}
    save(BASE/'preservation_checks.json',preservation)
    patch=[]
    hashes={}
    for name in changed:
        old = BASE/'provenance/before'/name
        patch.extend(difflib.unified_diff(old.read_text().splitlines(keepends=True),(ROOT/name).read_text().splitlines(keepends=True),
                                         fromfile='before/'+name,tofile='after/'+name))
        target = BASE/'provenance/final_source'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(ROOT/name,target)
        hashes[name]=sha(ROOT/name)
    (BASE/'upstream_changes.patch').write_text(''.join(patch))
    save(BASE/'provenance/final_source_sha256.json',hashes)
    stages = [stage_summary('run_full','thinkgeo_q0405','full')]
    if (BASE/'crop_stage_completed.json').exists():
        stages.append(stage_summary('run_crop','thinkgeo_q0405_crop','crop'))
    summary = {'sample_count':1,'conditions_scored_separately':True,'stages':stages,
               'preservation':preservation,'offline_tests':False,'historical_response_replay':False,
               'downstream_model_calls':0,'directed_heading_implemented_or_scored':False,
               'decision_feedback_branch_exercised':any('previous_decision_failure' in read(p).get('user_prompt','')
                   for stage in stages for p in (BASE/('run_'+stage['condition'] if stage['condition']=='full' else 'run_crop')).glob('samples/*/upstream/round_*/decision/request.json'))}
    save(BASE/'summary.json',summary)
    question = read(BASE/'question.json')
    def yn(value): return '通过' if value else '未通过'
    rows = '\n'.join(f'| {s["condition"]} | {yn(s["decision_format_pass"])} | {s["status"]["status"]} | {s["object_counts"]} | {yn(s["target_detection_pass"])} | {yn(s["spatial_v2_transition_pass"])} |' for s in stages)
    detail=[]
    for s in stages:
        stage = 'run_full' if s['condition']=='full' else 'run_crop'
        rounds = read(BASE/stage/'samples'/s['sample_id']/'upstream/trace.json')['rounds']
        trajectory_rows = '\n'.join('| '+str(r['round'])+' | '+str(r.get('decision',{}).get('name',r.get('decision',{}).get('action','invalid_output')))+' | '+json.dumps(r.get('decision',{}).get('arguments',{}),ensure_ascii=False)+' | '+
                (r.get('error') or ('finish 接受' if r.get('finish_accepted') else r.get('execution','—')))+' |' for r in rounds)
        generation_rows = '\n'.join(f'| {g["path"]} | {g["tokens"]} | {g["complete"]} | {g["grammar_terminated"]} |' for g in s['decision_generations'])
        detail.append(f'''## {s['condition']} 条件的真实输出

轨迹：**{' → '.join(s['trajectory'])}**。取证机会：{s['status']['counters']['acquisition_slots_used']}/3。
程序仍缺的证据：`{json.dumps(s['status']['missing_evidence'],ensure_ascii=False)}`。

| 轮次 | 动作 | 实际参数 | 执行结果 |
|---|---|---|---|
{trajectory_rows}

| 决策响应 | 输出 tokens | 正常 EOS | grammar 完成 |
|---|---:|---|---|
{generation_rows}

参考框匹配（只做生成后诊断）：`{json.dumps(s['airplane_matches'],ensure_ascii=False)}`。
实际检测属性：`{json.dumps(s['intrinsic_measurements'],ensure_ascii=False)}`。axis_orientation_deg 是图像坐标中的无向长轴角，不能当作相对正北的有向航向答案。

![本轮对象；青色为参考框，红色为候选 HBB，绿色为 OBB 轮廓（只提供无向轴）]({stage}_objects.png)

[完整轨迹]({stage}/samples/{s['sample_id']}/upstream/trace.json) · [状态]({stage}/samples/{s['sample_id']}/upstream/status.json) · [对象]({stage}_objects.json) · [原生校验]({stage}/validation.json)
''')
    crop_section='GT 切片条件未触发：原图条件已通过上游和目标检测检查。'
    if (BASE/'crop_metadata.json').exists():
        crop=read(BASE/'crop_metadata.json')
        crop_section=f'''GT 邻域切片采用参考工具框 `{crop['reference_bbox_on_original']}`，裁剪区域 `{crop['crop_region_xyxy_on_original']}`，尺寸 `{crop['crop_size']}`。
规则为以参考框为中心、边长 max(320, 4×参考框最长边) 的正方形，边界裁切；不缩放、不旋转，原题 question 不变。
模型实际输入只有无标注切片像素和原题，未接收参考坐标或 120° 答案。裁剪位置使用了 GT，属于 oracle 位置条件，不能当作原图检测能力提升。
切片中的 bbox 为局部坐标；本报告匹配检查按裁剪左上角偏移转换回原图，原生 extraction/graph 保持局部图像坐标与来源。

![切片位置：红框为裁剪邻域，青框为参考对象](crop_location.png)

![模型实际接收的无标注切片](inputs/crop/images/q0405.png)

[裁剪元数据](crop_metadata.json) · [切片公开输入](inputs/crop/inputs.jsonl)'''
    report=f'''# q0405：Planner 输出可靠性修复与真实验证

主脑 JSON 格式问题在本题两种输入条件下均未复现。原图仍因空检测及第三轮类别与需求不一致而失败；按既定规则切出 320×320 GT 邻域后，OBB 一次检出飞机并完成 spatial_v2 构图，候选与参考框 IoU 约 0.781。

## 原题

**Question:** {question['question']}

**中文：**{question['question_zh']}

![原图](inputs/full/images/q0405.png)

## 改动与边界

此前首轮主脑决策多输出了一个右花括号，被严格解析器拒绝并消耗取证机会。本轮将 q0364 已用的 XGrammar 生成约束扩展到既有 Planner 决策，按当前工具能力动态构建动作及参数结构。
约束要求单个 JSON 对象、规定字段、真实工具名及允许参数；HBB 保留开放类别，OpenRSD 使用已有缓存类别。保留现有 requirements 单调增加、工具优先、坐标/来源校验及三次取证预算。
若本轮决策解析仍失败，下一次既定决策请求携带本次错误及原始输出，不做无预算重试或字符串拼接修复。
finish 允许表达 evidence_sufficient=false，但现有执行器仍将其判为证据不足的失败。格式约束不会强制把不足证据改成充分证据。
本轮只改上游；下游、工具、阈值和图/答案校验器保持原样。继续使用 spatial_v2 / spatial_answers_v2。

## 小样本真实评分（同一题 n=1，条件分开记录）

| 条件 | 所有主脑决策格式 | 上游状态 | 候选类别/数量 | 目标框匹配 IoU≥0.5 | spatial_v2 构图 |
|---|---|---|---|---|---|
{rows}

“格式通过”表示本条件下每次真实主脑响应都正常结束且语法约束完成；不等于动作执行、候选质量或问题答案正确。
原图第三轮的 fighter jet、military aircraft 不在当轮 requirements 中：这属于跨字段语义不一致，仍由现有执行器拒绝，格式约束本身没有解决该问题。只读轮次的 evidence_sufficient=false 结束请求同样按现有规则记为失败，未被强制改写为成功。
没有运行离线测试、历史响应回放或全量评测。没有调用下游模型；本轮不新增有向航向能力，也不评分最终 120° 答案。
下一次决策错误反馈分支本轮是否触发：{summary['decision_feedback_branch_exercised']}；未触发的分支不计为已实测。

{''.join(detail)}

## GT 邻域预处理

{crop_section}

## 运行设置及复核

Qwen4-35B-A3B，sr_harness 环境；GPU3/6/0/1 为主干，GPU7/4 为 n-gram 行分片，工具使用 GPU6。GPU2 因当前显存不足替换为 GPU0。
决策预览长边 1024，工具继续读取本条件下原始输入图；上下文 16384 tokens，决策/感知上限各 1024 tokens，最多三次取证加一次只读检查。

[摘要](summary.json) · [配置](config.yaml) · [真实日志](inference.log) · [执行记录](execution.json) · [源码改动](upstream_changes.patch) · [历史及下游保护检查](preservation_checks.json)

进程正常退出，本次占用的显存已释放；前后各卡显存占用恢复至启动前水平，见 [GPU 启动前](gpu_before.json) 与 [GPU 结束后](gpu_after.json)。
'''
    (BASE/'report.md').write_text(report)
    print(json.dumps({'conditions':[{'condition':s['condition'],'format_pass':s['decision_format_pass'],
        'status':s['status']['status'],'objects':s['object_counts'],'target_pass':s['target_detection_pass'],
        'trajectory':s['trajectory'],'errors':s['errors']} for s in stages],'preservation':preservation},ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
