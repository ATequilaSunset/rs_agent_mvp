"""Post-run task evidence review; never repairs canonical outputs or reruns models."""
from datetime import datetime
from zoneinfo import ZoneInfo
import hashlib
import json
from pathlib import Path

BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[2]
RUN=BASE/'run_002'


def read(p):return json.loads(Path(p).read_text())
def save(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    summary=read(BASE/'summary.json');assert summary['samples']==5 and summary['completed']==2 and summary['failed']==3
    cases={c['sample_id']:c for c in summary['cases']}
    traces={sid:read(RUN/'samples'/sid/'upstream/trace.json') for sid in cases}
    facts={}
    for sid,c in cases.items():
        name='extraction_results.json' if c['status']=='completed' else 'extraction_results.partial.json'
        facts[sid]=read(RUN/'samples'/sid/'upstream'/name)
    garbage=RUN/'samples/thinkgeo_q0297/upstream'
    a=read(garbage/'round_02/perception/generation/response.json');b=read(garbage/'round_03/perception/generation/response.json')
    same=a['output_token_ids']==b['output_token_ids']
    limit=[]
    for r in (3,4):
        p=RUN/f'samples/thinkgeo_q0420/upstream/round_{r:02d}/decision/request.json'
        q=read(p);n=q['tensor_shapes']['input_ids'][-1]
        limit.append({'round':r,'input_tokens':n,'max_new_tokens':q['max_new_tokens'],'total_budget':n+q['max_new_tokens'],'context_limit':16384})
    review={'scope':'post-run human task coverage review; controller statuses, requirements, objects and graphs remain native',
        'created_at':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),'controller_completed':2,'controller_failed':3,
        'final_qa_accuracy_measured':False,'downstream_model_calls':0,'model_reruns_for_case_failures':0,
        'startup_attempts':read(BASE/'run_command.json')['attempts'],'cases':{
        'thinkgeo_q0051':{'controller_status':'completed','coverage':'bridge_boxes_present_lane_counts_missing',
            'note':'Two bridge bboxes do not encode lane markings/counts. Planner finish assumes lanes can be inspected within boxes, but the downstream input is a text graph without those pixels or lane_count facts.'},
        'thinkgeo_q0193':{'controller_status':'failed','coverage':'mask_area_present_axis_missing',
            'note':'OBB categories parameter was rejected. HBB and SAM3 used the remaining two acquisitions; both airplane axes stayed unknown. Directed tail-to-nose north heading is also distinct from an undirected 0..180 axis.',
            'measured_areas_px2':{o['id']:o['attributes'].get('area_px2') for o in facts['thinkgeo_q0193']['objects']}},
        'thinkgeo_q0297':{'controller_status':'failed','coverage':'four_buildings_only_garbage_observations_rejected',
            'note':'Both complete VLM detection JSONs include forbidden per-detection visual_evidence keys. No garbage candidates were committed; fixed visual subrequest did not receive the prior schema error.',
            'vision_complete':[a['complete'],b['complete']],'vision_output_tokens':[len(a['output_token_ids']),len(b['output_token_ids'])],
            'vision_outputs_identical_tokens':same},
        'thinkgeo_q0420':{'controller_status':'failed','coverage':'three_ship_axes_present_finish_context_overflow',
            'note':'First OBB call had invalid categories, corrected call retained 3 ships, 19 storage tanks and 4 harbors. Required ship facts were present, but following decision contexts exceeded the 16K budget before generation. No candidates were silently dropped.',
            'category_counts':cases['thinkgeo_q0420']['category_counts'],'program_missing_evidence':cases['thinkgeo_q0420']['missing_evidence'],'rejected_contexts':limit},
        'thinkgeo_q0432':{'controller_status':'completed','coverage':'undirected_axes_present_directed_motion_evidence_missing',
            'note':'Seven vehicle bboxes and undirected long axes cannot distinguish opposite headings (northwest vs southeast), or establish actual motion from one frame. Seven is a candidate count, not a northwest-moving-car answer.'}}}
    for sid,entry in review['cases'].items():
        entry['requirements']=cases[sid]['requirements'];entry['trajectory']=cases[sid]['trajectory']
        entry['successful_tool_observations']=cases[sid]['successful_tool_observations']
    hashes=read(BASE/'provenance/source_before.json');assert all(sha(ROOT/k)==h for k,h in hashes.items())
    save(BASE/'provenance/source_after.json',{k:sha(ROOT/k) for k in hashes})
    save(BASE/'task_coverage_review.json',review)
    notes='''## 任务证据审查

本批 **2/5 completed、3/5 failed 是上游控制器状态，不是问答正确率**。两道 completed 也存在题目所需证据的缺口；本轮没有运行下游、补造属性或改写原生结果。

| 题号 | 原生状态 | 实际交付与问题 |
|---|---|---|
| q0051 | completed | 检出两座桥，但只交付 bbox，没有车道数。Planner 认为可在框内检查道路标线，但文本图没有桥面像素或车道数属性，尚不能交给下游直接回答。 |
| q0193 | failed | 首轮 OBB 的 categories 参数非法；剩余机会用于 HBB 和 SAM3，得到两架飞机及 1472、1548 px² 的真实面积，仍缺 axis_orientation_deg。即使有无向长轴，也不能直接视为从机尾指向机头的 360° 北向航向。 |
| q0297 | failed | HBB 只检出 4 个建筑。VLM 两次都看到垃圾候选且正常结束，但每个 detection 多了 visual_evidence 字段，严格校验拒绝整次观测；没有垃圾候选入库。两次视觉请求未带入此前的规范化错误，输出 token 完全相同，重复失败。 |
| q0420 | failed | 首轮 OBB 参数非法，第二轮修正后保留 26 个对象：3 艘船、19 个储罐、4 个港口候选。ship 的声明需求已齐全，但第 3/4 轮输入分别为 18372/18488 tokens，已超过 16384 上下文上限，无法让主脑继续判断 finish。 |
| q0432 | completed | 交付 7 个车辆框与有效无向长轴。轴线无法区分西北与东南；没有车头/车尾或运动证据。7 是候选数，不能作为“向西北行驶车辆数”的答案。 |

q0193、q0297 最终 finish 均为 evidence_sufficient=false，未提供新事实。通用失败文案提到“不能提供新事实”，实际分支是证据不足。q0420 的 context_limit 则发生在决策生成之前，不能解释为模型输出了坏 JSON；该题程序 missing_evidence=[]，失败原因是后续上下文无法送入模型。

q0297 的视觉输出为 250/1024 tokens（两次均 complete=true），本次不是输出预算截断。该题若将 centroid 理解为像素形状质心，当前 bbox 中点也不能等同于真实质心；是否沿用基准参考中的框中心定义应另行明确。本轮未替换问题定义或计算答案。

q0420 的方向判断需要区分无向轴与有向航向。不同有效轴向可支持“并非同向”的否定判断；平行轴本身不能证明船首朝向相同。本轮没有生成下游答案。

完整轨迹、原始响应及精确计数见 task_coverage_review.json。全部五题仍使用同一批固定抽样、源码和配置；没有按运行结果换题，也没有在本轮调整工具参数默认值、上下文上限或预算。
'''
    assert same and len(a['output_token_ids'])==len(b['output_token_ids'])==250
    (BASE/'review_notes.md').write_text(notes)
    path=BASE/'report.md';text=path.read_text();anchor='| 题号 | 中文题意 | 上游状态 |';assert anchor in text
    text=text.replace(anchor,notes+'\n'+anchor,1)
    text+='\n\n[结构化任务证据审查](task_coverage_review.json) · [独立校验](independent_validation.json) · [运行命令与两次启动记录](run_command.json)\n'
    path.write_text(text)
    summary['task_coverage_review']='task_coverage_review.json';summary['final_qa_accuracy_measured']=False
    save(BASE/'summary.json',summary)
    print(json.dumps({'completed':2,'failed':3,'source_unchanged':True,'garbage_repeated_output_tokens':len(a['output_token_ids']),'garbage_repeated_tokens_identical':same,'context_overflows':limit},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
