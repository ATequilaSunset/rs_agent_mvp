"""Consolidate completed visual checks and finalize the in-place 50-case dataset."""
import csv
import hashlib
import importlib.util
import json
import math
import sys
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path

sys.dont_write_bytecode=True
OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]


def read(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def save(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def lines(p):return [json.loads(s) for s in Path(p).read_text().splitlines() if s.strip()]


def main():
    selected=read(OUT/'curation/sample_plan.json');selected_ids={s['task']['image_id'] for s in selected}
    reviews={};report_paths={}
    for p in sorted((OUT/'curation').glob('ai_visual_review_*.json'),key=lambda p:p.stat().st_mtime):
        if p.name=='ai_visual_review_summary.json':continue
        data=read(p)
        report_rows=data.get('rows',data.get('records',data.get('cases',[])))
        if not report_rows and data.get('image_id') and data.get('status'):report_rows=[data]
        for row in report_rows:
            reviews[row['image_id']]=row;report_paths[row['image_id']]=str(p.relative_to(OUT))
    unresolved=[(image_id,reviews.get(image_id,{}).get('status','missing')) for image_id in selected_ids if reviews.get(image_id,{}).get('status')!='pass']
    assert not unresolved,('Visual curation incomplete',unresolved)
    for image_id in selected_ids:
        current=read(OUT/'samples'/('dior-center-'+image_id)/'question.json')['question']
        checked=reviews[image_id].get('question',reviews[image_id].get('question_at_review'))
        if isinstance(checked,dict):checked=checked.get('question')
        assert checked is None or checked==current,('Visual report refers to a superseded question',image_id)
    metadata=[]
    for item in selected:
        image_id=item['task']['image_id'];sample=OUT/'samples'/('dior-center-'+image_id);m=read(sample/'review_metadata.json')
        m['ai_visual_review_status']='pass';m['ai_visual_review_report']=report_paths[image_id]
        m['ai_visual_review_reason']=reviews[image_id].get('reason',reviews[image_id].get('actual_visual_review',reviews[image_id].get('notes','')))
        m.setdefault('human_review_status','pending')
        save(sample/'review_metadata.json',m);metadata.append(m)
    (OUT/'review_records.jsonl').write_text(''.join(json.dumps(m,ensure_ascii=False,separators=(',',':'))+'\n' for m in metadata),encoding='utf-8')
    with (OUT/'review_checklist.csv').open(encoding='utf-8-sig',newline='') as f:reader=csv.DictReader(f);headers=reader.fieldnames;checklist=list(reader)
    for row in checklist:
        row['AI视觉初筛']='通过'
        # Preserve user-entered manual fields; source reviewer details remain in JSON.
    with (OUT/'review_checklist.csv').open('w',encoding='utf-8-sig',newline='') as f:writer=csv.DictWriter(f,fieldnames=headers);writer.writeheader();writer.writerows(checklist)
    page=(OUT/'index.html').read_text()
    if 'AI视觉初筛：通过' not in page:
        page=page.replace('<label>人工复核','<p>AI视觉初筛：通过；人工结论仍待确认。</p><label>人工复核')
    (OUT/'index.html').write_text(page,encoding='utf-8')
    replacements=read(OUT/'curation/replacements.json') if (OUT/'curation/replacements.json').exists() else []
    summary={'review_method':'AI visual inspection of actual source/annotation/center-geometry figures, not human approval',
        'selected_sample_count':50,'selected_pass_count':50,'selected_nonpass_count':0,
        'total_distinct_reviewed_candidates':len(reviews),'replaced_candidate_count':len(replacements),
        'excluded_image_ids':[r['removed_image_id'] for r in replacements],
        'human_review_status':'pending','inference_performed':False,
        'records':[{'image_id':m['image_id'],'status':'pass','report':report_paths[m['image_id']],
                    'reason':reviews[m['image_id']].get('reason',reviews[m['image_id']].get('actual_visual_review',''))} for m in metadata]}
    save(OUT/'curation/ai_visual_review_summary.json',summary)
    stats=read(OUT/'statistics.json');stats['AI_visual_review_passed_count']=50;stats['replaced_visual_candidates']=len(replacements)
    stats['complexity_counts']=dict(Counter(s['task']['complexity'] for s in selected))
    save(OUT/'statistics.json',stats)
    # Exact historical-ID explanation is an offline audit, never an input to new labels.
    old_path=ROOT/'results/exp_downstream/exp2/input_record.json'
    old=read(old_path);oldE=json.loads(old['messages'][1]['content'])['TEXT']['E'];ref=next(n for n in oldE if n['id']=='o006')
    def center(n):b=n['bbox'];return [(b[0]+b[2])/2,(b[1]+b[3])/2]
    rc=center(ref);eligible=[n for n in oldE if n['category']=='飞机' and n['id']!=ref['id'] and center(n)[0]<rc[0] and center(n)[1]>rc[1]]
    ranked=sorted(eligible,key=lambda n:math.dist(center(n),rc))
    new_gold=read(OUT/'samples/dior-center-12995/answer.json')
    save(OUT/'curation/12995_center_semantics_check.json',{
        'purpose':'Explain the user-provided historical figure IDs; excluded from model inputs and new label construction.',
        'historical_input':str(old_path),'historical_input_sha256':sha(old_path),
        'historical_reference_id':'o006','historical_reference_center':rc,
        'center_rule_historical_ids_nearest_first':[n['id'] for n in ranked[:2]],
        'historical_candidate_center_distances':[{'id':n['id'],'distance_px':math.dist(center(n),rc)} for n in ranked],
        'new_XML_reference':new_gold['reference'],'new_XML_answer':new_gold['answer'],
        'ID_correspondence':[{'historical_detector_id':'o005','new_XML_id':'o004'},{'historical_detector_id':'o002','new_XML_id':'o002'}],
        'old_box_boundary_rules_are_not_the_new_dataset_definition':True})
    assert [n['id'] for n in ranked[:2]]==['o005','o002'] and new_gold['answer']['target_ids']==['o004','o002']
    from transformers import AutoTokenizer
    tokenizer=AutoTokenizer.from_pretrained('/data/lz/models/Qwen3-32B',local_files_only=True)
    counts={}
    for name in ['graph.jsonl','full_graphs.jsonl']:
        values=[{'sample_id':r['id'],'input_tokens':len(tokenizer.apply_chat_template(r['messages'],tokenize=True,add_generation_prompt=True,enable_thinking=True))} for r in lines(OUT/name)]
        counts[name]={'minimum_input_tokens':min(v['input_tokens'] for v in values),'maximum_input_tokens':max(v['input_tokens'] for v in values),'total_input_tokens':sum(v['input_tokens'] for v in values),'output_budget_check':4096,'all_fit_model_context_40960_with_output':all(v['input_tokens']+4096<=40960 for v in values),'per_sample':values}
    assert counts['graph.jsonl']['all_fit_model_context_40960_with_output']
    save(OUT/'token_counts.json',{'tokenizer':'local Qwen3-32B','thinking_template':True,'LLM_inference_performed':False,'variants':counts})
    save(OUT/'evaluation_spec.json',{'primary_metric':'exact target-ID set accuracy over all 50 samples',
         'secondary_metrics':['target precision/recall/F1','target-count accuracy','strict JSON validity','exact ordered-list accuracy for distance tasks'],
         'invalid_or_null_outputs':'Retained in denominator, zero correct targets; report format and inference failures separately.',
         'duplicate_or_unknown_IDs':'Invalid prediction; do not silently repair IDs.',
         'distance_order':'nearest ascending, farthest descending; report ordering separately from object-set selection',
         'pure_position_order':'E/XML order is canonical; primary correctness compares the target set',
         'ground_truth_inputs':'Use ground_truth.jsonl offline only; never add answer/reference/eligibility annotations to model messages.'})
    cjk={'airplane':'飞机','vehicle':'车','ship':'船','baseballfield':'棒球场','basketballcourt':'篮球场','tenniscourt':'网球场','storagetank':'储罐','windmill':'风力发电机','bridge':'桥梁'}
    tasks=lines(OUT/'tasks.jsonl')
    table='\n'.join(f"| {i+1} | [{t['image_id']}](samples/{t['sample_id']}/review.png) | {'纯方位' if t['task_type']=='relative_position' else '方位+距离'} | {t['question']} |" for i,t in enumerate(tasks))
    counts_text='、'.join(f'{cjk[k]} {v}' for k,v in stats['target_category_counts'].items())
    text=f'''# DIOR 中心相对位置数据集：50 题

已构建 50 道题、50 张不同原生 DIOR test 图片。包含 **10 题纯方位筛选、40 题方位加距离筛选（最近 20、最远 20）**，没有包含任务。方位与距离全部使用对象中心点。全部 {stats['all_XML_object_count']} 个原 XML 对象保留，没有按答案删对象。

入口：[逐题图文检查](index.html)、[人工复核 CSV](review_checklist.csv)、[统计](statistics.json)、[校验](validation.json)、[AI 视觉初筛记录](curation/ai_visual_review_summary.json)。逐题图位于 `samples/dior-center-<image_id>/review.png`，中心几何与全部候选表位于 `center_geometry.png`，13 张总览位于 `overviews/`。

## 中心点规则

原图左上角为原点，x 向右、y 向下。中心为 `[(xmin+xmax)/2,(ymin+ymax)/2]`。

- 左/右：候选中心 x 小于/大于参照中心 x。
- 上/下：候选中心 y 小于/大于参照中心 y。
- 左上、右上、左下、右下：对应的两个不等式同时成立，不按八个角度扇区划分。
- 单轴方位是半平面，不额外限制另一轴；也不要求候选框整体越过参照框边界。
- 最近/最远统一用中心到中心欧氏距离；先筛方位，再取 top-k。最近按距离升序、最远按距离降序；纯方位“所有”按原 XML/E 顺序输出。参照物自身排除。
- “最上/最下/最左/最右”的参照物按中心极值确定，参照近似并列的候选题在选题阶段排除，不引入样本专属答案提示。

完整协议见 [task_spec.json](task_spec.json) 与 [system_prompt.txt](system_prompt.txt)。框沿用原 HBB 像素坐标，不做归一化、1-based/0-based 转换或重画。

## 12995：与历史截图编号的关系

你的判断成立。历史检测图以 o006 为参照，按新中心口径，最近两架按近到远为 **o005、o002**，距离约 77.125、104.576 像素；因此集合就是你指出的 o002/o005。

本数据集统一使用原 XML 顺序生成对象 ID，原 XML 中参照是 **o003**，对应答案按近到远为 **o004、o002**，距离约 77.435、102.398 像素。历史 o005 对应这里的 XML o004。编号变化不代表目标变化。核验见 [12995 中心几何图](samples/dior-center-12995/center_geometry.png) 与 [编号/数值对照](curation/12995_center_semantics_check.json)。

这是新的判定口径，旧框边界方向规则和旧 gold 不能直接沿用。原有 `knowledge_base/rs_graph_qa/v0.1.0` 含旧几何规则，后续知识库实验需先按本协议对齐通用规则；本次没有修改旧知识库或旧实验。

## 数据来源与筛选

来源为 `/data/lz/DIOR/JPEGImages-test/`、`Annotations/Horizontal Bounding Boxes/`，划分以 `ImageSets/Main/test.txt` 为准。原生 test 共 11738 图，图片/XML 一一对应，train/val/test 编号不重合。源审计排除了 19 个图像/XML 尺寸不一致场景和 3 个零面积框场景，未使用旧检测预测、模型回答或旧生成 gold 来构造新答案。

保留 12995 作为用户举例的已见规则控制，其余 **49 张没有进入前述 samples650/test 的 50 图池**。这仅描述本地实验历史，不宣称模型预训练从未见过 DIOR。

自动筛选要求参照极值间隔至少 20px、相关候选中心对方位分界轴的间隔至少 8px、相关框短边至少 12px；避免参照/目标中心落入对方大框。距离 top-k 边界间隔至少 `max(10px, 5%×边界距离)`，已选答案的相邻距离也留出间隔。这些是选题质量门槛，不改变关系的严格中心不等式。12995 的贴边参照作为用户要求的已见控制保留，已单独记录。

AI 对实际原图、标注和中心几何图进行视觉初筛，已检查 {len(reviews)} 个候选，替换了 {len(replacements)} 个有漏标/局部框/实例不清疑点的场景；拒收理由和图件在 [替换记录](curation/replacements.json) 与 `curation/rejected_*` 中。最终 50 题 AI 初筛均通过，**人工复核状态仍为待确认**，不把 XML/数学自洽等同于人工确认完全无漏标。原 XML 全部缺少 difficult/truncated/occluded 字段，未据此声称没有遮挡或难例。

目标类别配额为 {counts_text}。初始对象数层配额在视觉替换时允许让位于标注清晰度，最终分布以 statistics.json 为准。没有按 LLM 答题表现选题，本次未调用 LLM。

## 文件与模型输入

| 文件 | 用途 |
|---|---|
| `inputs.jsonl` | 50 道问题及图片/TEXT 路径，不含答案 |
| `graph.jsonl` | 下游直接输入：新中心协议 system + query + TEXT；E 保留全部对象，V 保留全部目标类别候选→参照物的方向与中心距离，不按方位或 top-k 预筛 |
| `full_graphs.jsonl` | 同一 query/E 的全部有向对象对中心关系，可做全量 V 对照 |
| `ground_truth.jsonl` | 离线答案、参照和选择规则；不送入模型 |
| `tasks.jsonl` | 离线任务分层、候选和质量间隔；不送入模型 |
| `samples/*/original.jpg`, `annotation.xml` | 原图与完整 XML 的逐字节副本 |
| `samples/*/all_xml_objects.json` | 全对象、原类别/规范类别、bbox、中心和 XML 顺序 |
| `samples/*/TEXT.json`, `full_TEXT.json` | 两种 TEXT，与 JSONL 实际输入一致 |
| `samples/*/question.json`, `answer.json`, `task.json` | 题目、离线答案、任务配置 |
| `samples/*/review_metadata.json` | 来源哈希、全部候选证据、初筛状态 |
| `review.png`, `gt_annotations.png`, `center_geometry.png` | 人工核验图，不是模型预测，也不作为下游模型输入 |
| `manifest.json`, `validation.json`, `token_counts.json` | 版本、哈希、独立 query/XML/图/答案一致性校验与输入长度 |

主输入 graph.jsonl 的最大输入长度为 **{counts['graph.jsonl']['maximum_input_tokens']} tokens**（本地 Qwen3-32B thinking 模板，仅分词未推理），加 4096 输出预算可放入 40960 上下文。其他提示或知识条目加入后需重新计数。

主图的参照投影已由程序完成，并通过 query+E 独立核验；它用于检查候选的方位筛选和排序，不能单独代表 LLM 自行寻找参照物的能力。评估建议以全部 50 题的目标集合完全正确率为主，将严格 JSON、对象选择和距离顺序分别报告，见 [evaluation_spec.json](evaluation_spec.json)。

用当前服务器解释器校验：

```bash
cd /data/lz/pythonProjects/RS_Agent_MVP/dataset/DIOR_center_relative_50
/data/wgq/anaconda3/envs/rs_agent/bin/python validate_dataset.py
```

固定 50 题的来源/选题计划在 `curation/sample_plan.json`；`materialize.py` 从该计划重建产物，`curate.py` 仅用于重新选题，默认不会覆盖已有计划。源审计可由 `scan_sources.py` 复现。后续调整直接在本目录修改并同步清单、图件和 manifest。

## 50 道问题

| 序号 | 图号与核验图 | 题型 | 问题 |
|---|---|---|---|
{table}
'''
    revision_path=OUT/'curation/user_revisions.json'
    if revision_path.exists():
        revision=read(revision_path)
        text+='\n## 本目录内人工反馈修订\n\n'+revision.get('readme_note','')+'\n\n详细变更见 [user_revisions.json](curation/user_revisions.json)。修订只更新当前目录，没有新建数据集版本目录。\n'
    (OUT/'README.md').write_text(text,encoding='utf-8')
    manifest=read(OUT/'manifest.json');manifest['release_status']='curated_v1_pending_human_review'
    manifest['AI_visual_review_status']='50_of_50_passed';manifest['human_review_status']='pending'
    manifest['statistics']=stats;manifest['independent_geometry_validation_passed']=read(OUT/'validation.json')['passed']
    manifest['coverage']={'directions':8,'target_categories':9,'task_types':2,'single_reference':True,'containment_tasks':False,'all_primary_inputs_include_all_XML_objects':True}
    manifest['excluded_task_types']=['containment','heading','multi_reference','multi_hop']
    manifest['coverage_gaps']=['No empty-answer or deliberately missing-evidence cases.','AI visual screening is not human ground-truth adjudication.','The new protocol must be aligned before using the legacy knowledge base.']
    manifest['updated_at_utc']=datetime.now(timezone.utc).isoformat()
    manifest['artifact_sha256']={str(p.relative_to(OUT)):sha(p) for p in sorted(OUT.rglob('*')) if p.is_file() and p.name!='manifest.json'}
    save(OUT/'manifest.json',manifest)
    print(json.dumps({'samples':50,'AI_passed':50,'replaced_candidates':len(replacements),'token_counts':{k:{a:b for a,b in v.items() if a!='per_sample'} for k,v in counts.items()}},ensure_ascii=False))


if __name__=='__main__':main()
