"""Keep qualitative task coverage separate from the controller's completion flag."""
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import re
from zoneinfo import ZoneInfo

BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[2]
RUN=BASE/'run_001'


def read(path):return json.loads(Path(path).read_text())
def save(path,value):Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')


def main():
    summary=read(BASE/'summary.json')
    refs=read(BASE/'provenance/ThinkGeoBench.snapshot.json')
    cases={c['sample_id']:c for c in summary['cases']}
    assert summary['completed']==3 and summary['failed']==2
    span_objects=read(RUN/'samples/thinkgeo_q0068/upstream/extraction_results.json')['objects']
    # Post-run location/size review; never used to select the upstream outputs.
    top=min((o for o in span_objects if o['attributes']['area_px2']>10000),key=lambda o:o['bbox'][1])
    span=top['bbox'][2]-top['bbox'][0]
    graph=read(RUN/'samples/thinkgeo_q0386/transition/graph.json')
    distance=next(e['value'] for e in graph['V'] if e['relation']=='dist_center_px')
    expressions=[call['function']['arguments']['expression'] for d in refs['386']['dialogs']
                 for call in d.get('tool_calls',[]) if call['function']['name']=='Calculator']
    assert '0.6px/meter' in refs['386']['dialogs'][0]['content']
    assert '* 0.6' in expressions[-1]
    q329=read(RUN/'samples/thinkgeo_q0329/upstream/trace.json')['rounds']
    last=q329[-1]['decision']
    assert last['action']=='finish' and last['evidence_sufficient'] is False
    vision=read(RUN/'samples/thinkgeo_q0329/upstream/round_02/perception/generation/response.json')
    assert vision['complete'] is False
    q393=read(RUN/'samples/thinkgeo_q0393/upstream/trace.json')['rounds']
    capabilities=read(RUN/'samples/thinkgeo_q0393/upstream/tool_capabilities.json')
    assert 'above_ground_swimming_pool' not in capabilities['segment_objects']['supported_categories']
    before=read(BASE/'provenance/source_before.json')
    assert all(hashlib.sha256((ROOT/k).read_bytes()).hexdigest()==h for k,h in before.items())
    review={'scope':'post-run task coverage review; does not change canonical statuses, requirements or graphs',
        'updated_at':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),'controller_completed':3,'controller_failed':2,
        'final_qa_accuracy_measured':False,'model_or_tool_retries_added_after_run':False,
        'cases':{
          'thinkgeo_q0068':{'controller_status':'completed','review':'mask_and_bbox_present_but_wingspan_not_explicitly_measured',
             'objects':5,'diagnostic_object_id':top['id'],'horizontal_bbox_span_px':span,
             'horizontal_span_m_if_wings_horizontal':span*.1405,
             'qualification':'Horizontal bbox width is an offline proxy, not a measured wingtip-to-wingtip distance; native graph has no valid orientation/wingtip endpoints.'},
          'thinkgeo_q0293':{'controller_status':'completed','review':'missing_runway_reference_geometry',
             'objects':6,'requirements':cases['thinkgeo_q0293']['requirements'],
             'qualification':'Six airplane boxes match the reference count, but no runway object/region was extracted to verify runway membership.'},
          'thinkgeo_q0329':{'controller_status':'failed','review':'detection_recall_and_truncated_visual_fallback',
             'vision_output_tokens':len(vision['output_token_ids']),'vision_complete':False,
             'planner_chosen_retry_parameters':q329[2]['decision']['arguments'],
             'final_evidence_sufficient':False,'final_reason':last['reason'],
             'qualification':'The generic final error does not mean new facts were supplied. The finish was rejected because evidence_sufficient=false; the agent explicitly recognized missing road cars.'},
          'thinkgeo_q0386':{'controller_status':'completed','review':'positions_present_with_reference_unit_conflict',
             'objects':2,'pixel_distance':distance,'meters_if_question_px_per_m':distance/.6,
             'meters_if_reference_m_per_px':distance*.6,'reference_expression':expressions[-1],
             'qualification':'Question says 0.6 px/meter while reference multiplies by 0.6 as m/pixel. No downstream numerical answer was generated.'},
          'thinkgeo_q0393':{'controller_status':'failed','review':'category_binding_rejected_and_shape_acquisition_path_missing',
             'objects':1,'sam3_binding_error':q393[1]['error'],'perception_error':q393[2]['error'],
             'vision_generation_requests':cases['thinkgeo_q0393']['counters']['vision_generation_requests'],
             'qualification':'Raw category name and normalized HBB category did not match for guidance. SAM3 vocabulary also lacks this category. Requested color was undeclared and would not resolve missing mask/area/shape; no attribute perception reached the VLM.'}},
        'pipeline_source_unchanged':True,'downstream_model_calls':0}
    save(BASE/'task_coverage_review.json',review)
    summary['task_coverage_review']='task_coverage_review.json'
    summary['observed_limitations']=['q0293 missing runway evidence despite completed status',
       'q0329 visual fallback truncated at its configured output budget',
       'q0393 category guidance binding and missing shape acquisition path',
       'q0386 question/reference GSD unit conflict']
    save(BASE/'summary.json',summary)
    notes=f'''## 任务证据审查：不能把 completed 当作答对

| 题目 | 程序状态 | 事后审查 |
| --- | --- | --- |
| q0068 | completed | 获得 5 架飞机的 bbox、真实 mask 和像素面积。尚未显式测量翼尖端点/翼展；不能直接视为已正式回答翼展。 |
| q0293 | completed | 获得 6 架飞机，与参考总数一致；但没有跑道几何/对象证据，无法从交付图直接验证“同一跑道”。这是需求规划遗漏的风险。 |
| q0329 | failed | 首次 HBB 空检测；视觉补检在 {len(vision['output_token_ids'])} token 上限处截断；Planner 最后自行改用 vehicle/car、conf=0.1 重试，仅得 1 个候选，明确判断道路车辆证据不全。 |
| q0386 | completed | 获得 2 架飞机和像素距离。首轮 JSON 多了一个右花括号被拒，消耗一次机会，后续恢复。另有题目/参考单位冲突，见下文。 |
| q0393 | failed | 检出 1 个泳池；SAM3 框绑定未通过，随后颜色取证因未声明该属性被拒。掩码与面积仍未知，且没有有效形状取证。 |

q0329、q0393 的最后一次判断都为 `finish` 且 `evidence_sufficient=false`。当前通用错误文案提到“不能提供新事实”，但两次结束决策均未提供新事实；实际被拒原因是未声明证据充分。q0329 虽然程序 `missing_evidence=[]`，MLLM 仍根据原图判断检测召回明显不足，最终没有强制成功。两次错误与不足均保留原始轨迹。

q0393 的第二轮把 `above-ground swimming pool` 原始文本传给分割框绑定，HBB 实际类别为规范化的 `above_ground_swimming_pool`，因此先被拒绝绑定；同时 SAM3 的已配置词表确实不含该类别。第三轮要求 `color`，但需求中只有 bbox/mask/area，因此在调用模型前就被拒绝；颜色也不能替代形状。该题没有有效的属性视觉生成请求，不能据此断言 Qwen4 自身不能识别椭圆。

### 离线数值诊断（不是下游作答）

- q0068：顶部大飞机候选为 {top['id']}，mask 外接框横向宽度 {span} 像素。在机翼近似水平这一假设下，横向跨度约为 {span*.1405:.2f} 米，数值接近参考 47 米。当前图未交付可验证的机翼方向或翼尖端点，此计算只说明 bbox 代理在该样本上接近参考，不能证明完整翼展测量正确；可视化中的掩码边缘也应独立评估。
- q0386：交付图的中心距离为 {distance:.6f} 像素。原题写的是 **0.6 px/meter（像素/米）**，按字面应除以 0.6，得到约 **{distance/.6:.2f} 米**；参考却使用乘以 0.6 的算式，按本次框会得到约 **{distance*.6:.2f} 米**，接近参考 137 米。这是题目单位与参考算式的冲突，不应直接作为上游定位错误。原问题、翻译和参考均原样保存，未自动修正。

原始状态仍为 3 completed、2 failed；本审查没有重写结果、补充模型请求或以参考答案反向修改需求。详见 `task_coverage_review.json`。
'''
    (BASE/'review_notes.md').write_text(notes)
    path=BASE/'report.md';text=path.read_text()
    text=re.sub(r'<!-- task-review-start -->[\s\S]*?<!-- task-review-end -->\n*','',text)
    anchor='| 题号 | 中文题意 | 上游状态 |'
    assert anchor in text
    text=text.replace(anchor,'<!-- task-review-start -->\n'+notes+'\n<!-- task-review-end -->\n\n'+anchor,1)
    path.write_text(text)
    print(json.dumps({'review_file':str(BASE/'task_coverage_review.json'),'q386_pixel_distance':distance,
        'q386_unit_conflict':True,'q68_horizontal_proxy_m':span*.1405,'pipeline_unchanged':True},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
