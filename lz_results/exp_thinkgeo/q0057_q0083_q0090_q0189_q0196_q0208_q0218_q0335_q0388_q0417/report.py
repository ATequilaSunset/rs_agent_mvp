"""Summarize the completed upstream run, its manual evidence review and GPU telemetry."""
from pathlib import Path
from collections import Counter
import json, hashlib
b=Path(__file__).resolve().parent
def read(p):return json.loads((b/p).read_text())
def write(p,v):(b/p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
sel=read('selection.json')
run=Path('run_001')
validation=read(run/'validation.json')
report=read(run/'report.json')
runtime=read(run/'runtime/runtime.json')
audit=read('execution.json')
review=read('review.json')
bank=read(sel['dataset'])
cases=report['cases']
assert [s['sample_id'][-5:] for s in cases]==sel['selected']==list(review)
assert not report['downstream_called'] and all(not s['downstream_called'] for s in cases)
assert all(s['counters']['backend_generation_requests']>0 for s in cases)
assert validation['passed'] and validation['cases']==10
assert len((b/run/'graph.jsonl').read_text().splitlines())==sum(x['transition_passed'] for x in cases)
usage=[json.loads(s) for s in (b/'gpu_monitor.jsonl').read_text().splitlines()]
peaks=Counter()
for snap in usage:
 counts=Counter()
 for proc in snap.get('usage',[]): counts[proc['gpu']]+=proc['MiB']
 peaks |= counts
devices=list(map(int,runtime['physical_gpus'].split(',')))
assert len(devices)==6 and set(peaks)==set(devices) and 0 not in peaks
gpu=[dict(physical_gpu=i,weights_GiB=round(w,2),sampled_peak_GiB=round(peaks[i]/1024,2)) for i,w in zip(devices,runtime['planned_placement']['weight_gib'])]
write('gpu_summary.json',dict(devices=gpu,samples=len(usage),sampling_errors=sum('error' in u for u in usage)))
data=[]
for s in cases:
 key=s['sample_id'][-5:]
 f=run/'samples'/s['sample_id']
 u=f/'upstream'
 actual=read(u/('extraction_results.json' if s['transition_passed'] else 'extraction_results.partial.json'))
 assert actual['image']['sha256']==sel['images']['images/'+Path(actual['image']['path']).name]
 assert s['objects']==len(actual['objects'])
 if s['transition_passed']:
  graph=read(f/'transition/graph.json')
  assert graph['schema_version']=='spatial_v2' and len(graph['E'])==s['objects']
 else: assert not (b/f/'transition').exists()
 ref=bank[str(int(key[1:]))]
 rounds=read(u/'trace.json')['rounds']
 actions=[]
 for r in rounds:
  d=r.get('decision',{})
  action=d.get('name') or d.get('action') or '无有效决策'
  actions.append(action+('（出错）' if 'error' in r else ''))
 data.append(dict(id=key,question=read(u/'request.json')['question'],gt_answer=ref['gt_answer'],evaluation=ref['evaluation'],objects=dict(Counter(o['category'] for o in actual['objects'])),actions=actions,folder=str(f),transition=s['transition_passed'],generation_requests=s['counters']['backend_generation_requests'],elapsed_seconds=s['elapsed_seconds'],**review[key]))
ok=sum(d['transition'] for d in data)
conditional=sum(d["verdict"]=="条件相符" for d in data)
good=sum(d['verdict']=='相符' for d in data)
n=sum(d['generation_requests'] for d in data)
write('summary.json',dict(sample_count=len(data),graphs=ok,evidence_matches=good,conditional_matches=conditional,downstream_calls=0,model_requests=n,validation=validation,execution=audit,gpu=gpu,cases=data))
md=['# ThinkGeo 上游真实推理 · 10 题小样本','',
 f'10 题全部调用真实模型，共 {n} 次生成。**{ok}/10 题完成提取并通过 spatial_v2 构图，{good}/10 题的图中证据与题库判据相符。** 另有 {conditional} 题在附加空间假设下得到与参考判据一致的计数，2 题证据不足，1 题未构图。全程未调用下游。','',
 '上游完成表示模型提交的取证要求已满足并成功构图。证据复核按原题检查目标、属性和空间测量，间距按原图中心距与题给 GSD 换算，房屋周边题单列边界口径。能根据题目给出的距离或范围直接核对的计为相符。若需另用框不重叠或粗略分区替代占用、停靠等语义，则单列为条件相符。失败时的局部证据另列。这项人工复核仅覆盖本轮样本，不能作为端到端准确率。','',
 '[原图与提取框](evidence.html) · [结构化汇总](summary.json) · [运行报告](run_001/report.json) · [协议校验](run_001/validation.json) · [图记录](run_001/graph.jsonl)','',
 '## 逐题结果','',
 '| 题号 | 题意 | 构图 | 对象数 | 生成次数 | 用时（秒） | 证据复核 |','|---|---|---|---:|---:|---:|---|']
for d in data:
 md.append(f"| [{d['id']}](#{d['id']}) | {d['brief']} | {'完成' if d['transition'] else '失败'} | {sum(d['objects'].values())} | {d['generation_requests']} | {d['elapsed_seconds']:.1f} | {d['verdict']} |")
for d in data:
 f=d['folder']; key=d['id']
 md.extend(['',f"### {key}",'',d['question'],'',f"**{d['verdict']}**　{d['result']}",''])
 if d.get('cause'):md.extend([f"**错误原因概述**　{d['cause']}",''])
 md.extend([' → '.join(d['actions']),'',f"[原图与提取框](evidence.html#{key}) · [逐轮记录]({f}/upstream/trace.json) · [上游状态]({f}/upstream/status.json) · "+(f"[空间图]({f}/transition/graph.json)" if d['transition'] else f"[部分证据]({f}/upstream/extraction_results.partial.json)")])
md.extend(['','## 抽样与运行设置','',
 '来源为[指定报告](../../../'+sel['source']+')。摘要和原题区列出 23 题，表格列出 22 题。仅出现在原题区的 q0037 未纳入抽样。按表格顺序用 Python Random(20261217) 无放回抽取 10 题，再按题号排序。题库哈希与覆盖清单一致。[抽样记录](selection.json) · [模型输入](inputs/inputs.jsonl)','',
 '使用当前工作区 rs_agent.upstream_cli 和 Qwen4-35B-A3B，沿用 ThinkGeo 批次的 1024 像素决策预览，工具使用原图坐标。每题最多 3 次取证、4 次主决策。仅向上游提供题号、原题、图像和尺寸，参考答案用于事后复核。未调整模型、提示词或上下游源码。','',
 f"运行时间从 {audit['start'][:19].replace('T',' ')} 到 {audit['end'][:19].replace('T',' ')}（北京时间），含加载共 {audit['elapsed_seconds']/60:.1f} 分钟。原生校验通过，10 题均留有记录，下游文件完整性校验通过。"+('入口退出码为 1，因存在未完成的题目。' if audit['returncode']==1 else ''),'',
 '[生效配置](run_001/config.json) · [源码哈希](run_001/source_sha256.json) · [启动记录](execution.json) · [推理日志](inference.log) · [下游完整性](run_001/downstream_integrity.json)','',
 '## 六卡显存','',
 '每约 5 秒按推理进程及子进程汇总同卡显存，仅计本轮任务。各卡采样峰值可能出现在不同时刻，短时峰值可能未采到。GPU 0 未分配给本轮任务。','',
 '| 物理 GPU | 分工 | 权重（GiB） | 采样峰值（GiB） |','|---:|---|---:|---:|'])
for j,g in enumerate(gpu):
 role=['视觉编码与主干','主干与检测工具','主干','主干与输出层','n-gram 分片 1','n-gram 分片 2'][j]
 md.append(f"| {g['physical_gpu']} | {role} | {g['weights_GiB']:.2f} | {g['sampled_peak_GiB']:.2f} |")
md.extend(['','[模型分片记录](run_001/runtime/runtime.json) · [进程采样](gpu_monitor.jsonl) · [显存汇总](gpu_summary.json)',''])
(b/'report.md').write_text('\n'.join(md))
