"""Summarize native q0393 retest and the separately recorded tool integration probe."""
from datetime import datetime
from zoneinfo import ZoneInfo
import hashlib
import json
import os
from pathlib import Path
import shutil

BASE=Path(__file__).resolve().parent
BATCH=BASE.parent
ROOT=BASE.parents[3]
RUN=BASE/'run_001'
UP=RUN/'samples/thinkgeo_q0393/upstream'
OLD=BATCH/'run_001/samples/thinkgeo_q0393/upstream'
VERIFY=ROOT/'output/upstream_migration/q0393_fixes_20261212_001'


def read(p):return json.loads(Path(p).read_text())
def save(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    from rs_agent.upstream_cli import validate_upstream_run
    status=read(UP/'status.json');old=read(OLD/'status.json');trace=read(UP/'trace.json');req=read(UP/'request.json')
    name='extraction_results.json' if status['status']=='completed' else 'extraction_results.partial.json'
    extraction=read(UP/name)
    validation=validate_upstream_run(RUN);save(BASE/'independent_validation.json',validation)
    assert validation['passed'],validation
    for name in ('downstream_before.json','historical_artifacts_before.json'):
        assert all(sha(ROOT/n)==h for n,h in read(VERIFY/name).items())
    assert all(sha(ROOT/n)==h for n,h in read(VERIFY/'source_after.json').items())
    probe=read(BASE/'sam3_tool_probe/report.json') if (BASE/'sam3_tool_probe/report.json').exists() else {'error':read(BASE/'sam3_tool_probe/error.json')}
    shape_generations=[]
    for path in sorted(UP.glob('round_*/perception/*/generation/response.json')):
        a=read(path);q=read(path.with_name('request.json'))
        shape_generations.append({'response':str(path.relative_to(BASE)),
            'content':a['content'],'complete':a['complete'],'output_tokens':len(a['output_token_ids']),
            'max_new_tokens':q['max_new_tokens'],'crop':q['image_path']})
    summary={'created_at':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),
        'old_status':old,'new_status':status,'native_shape_generations':shape_generations,
        'native_objects':[{'id':o['id'],'category':o['category'],'bbox':o['bbox'],
                          'shape':o['attributes'].get('shape'),'shape_status':o['attribute_status'].get('shape')} for o in extraction['objects']],
        'independent_validation':validation,'sam3_tool_probe':probe,
        'downstream_unchanged':True,'historical_artifacts_unchanged':True,'source_unchanged_since_tests':True,
        'code_verification':read(VERIFY/'verification.json')}
    save(BASE/'summary.json',summary)
    shutil.copy2(req['image']['path'],BASE/'original_q0393.png')
    os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.cache/matplotlib'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    from matplotlib.patches import Rectangle
    from PIL import Image
    import numpy as np
    font='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
    if Path(font).exists():
        font_manager.fontManager.addfont(font)
        plt.rcParams['font.family']=[font_manager.FontProperties(fname=font).get_name(),'DejaVu Sans']
    image=np.asarray(Image.open(req['image']['path']).convert('RGB'))
    fig,axes=plt.subplots(1,3,figsize=(16,6),layout='constrained')
    axes[0].imshow(image)
    for obj in extraction['objects']:
        x1,y1,x2,y2=obj['bbox'];axes[0].add_patch(Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor='#ff793b',lw=2))
        axes[0].text(x1,y1-5,obj['id']+' '+str(obj['attributes'].get('shape','unknown')),color='white',fontsize=9,
            bbox={'facecolor':'#163047','alpha':.9,'pad':2})
    axes[0].set_title('原生上游交付候选\n状态：'+status['status'])
    if shape_generations:
        axes[1].imshow(Image.open(shape_generations[0]['crop']),interpolation='nearest')
        axes[1].set_title('实际送给 Qwen4 的对象裁剪\n原始视觉响应见报告')
    else:
        axes[1].text(.1,.5,'没有原生属性视觉请求',transform=axes[1].transAxes);axes[1].set_title('原生属性取证')
    axes[2].imshow(image)
    probe_obs=BASE/'sam3_tool_probe/observation.json'
    if probe_obs.exists():
        obs=read(probe_obs)
    elif probe.get('observation'):
        obs=read(probe['observation'])
    else:obs={'detections':[]}
    for d in obs['detections']:
        with np.load(d['mask_path'],allow_pickle=False) as loaded: mask=loaded['mask'].astype(bool)
        overlay=np.zeros((*mask.shape,4));overlay[mask]=[.95,.2,.1,.7]
        axes[2].imshow(overlay)
    axes[2].set_title('SAM3 新类别工具验收\n'+str(len(obs['detections']))+' 个真实掩码；'+('原生 Planner 动作' if probe.get('observation') else '独立工具调用'))
    for ax in axes:ax.axis('off')
    fig.suptitle('q0393：类别规范化、开放类别分割与对象 shape 取证验收',fontsize=15)
    fig.savefig(BASE/'01_acceptance.png',dpi=180);plt.close(fig)
    rows=[]
    for entry in trace['rounds']:
        d=entry.get('decision',{})
        outcome=entry.get('error','finish accepted' if entry.get('finish_accepted') else entry.get('execution',''))
        rows.append(f"| {entry['round']} | {d.get('action','invalid_output')} / {d.get('name','')} | `{json.dumps(d.get('arguments',{}),ensure_ascii=False)}` | {outcome} |")
    shape_text=', '.join(o['id']+'='+str(o['attributes'].get('shape','unknown')) for o in extraction['objects'])
    report=f'''# q0393 上游修复与真实验收

原题：{req['question']}

中文：检测所有地上式泳池，并判断各自的形状是矩形、椭圆形还是圆形。

**旧状态：{old['status']}；新状态：{status['status']}。** 新交付 {len(extraction['objects'])} 个候选：{shape_text}。

本轮只迭代上游，包含以下改动：

1. 分割请求与 HBB 共用类别规范化，英文别名和下划线规范名可绑定同一批真实框；保留全部候选、原始精度和来源校验。
2. SAM3 接收已获 HBB 框的新英文类别。已知词表作为提示词映射，新类别使用规范类别的英文词组；必须先有同图 HBB 框，不执行纯文本回退。
3. 支持对象自身 shape 取证，保留对象绑定裁剪、原始模型响应、属性来源及未知/冲突状态。只问形状类别时初始需求为 bbox + shape；需要面积或精确轮廓时仍必须取得真实 mask。shape 不替代 mask/area_px2，不删除未完成需求。

配置继续使用上轮已授权的 perception_tokens=1024，本轮未改运行配置。Qwen4、GPU3/6/2/7、三次取证预算及工具默认阈值保持现有设置。没有调用下游；图协议为 spatial_v2，答案协议仍为 spatial_answers_v2。共用图校验器仅补充 shape 属性值验证，下游代码和提示词保持不变。

![实际裁剪、候选与工具级掩码验收](01_acceptance.png)

| 轮次 | 动作 | 参数 | 执行结果 |
|---|---|---|---|
'''+ '\n'.join(rows)+f'''

实际 requirements：

```json
{json.dumps(status['requirements'],ensure_ascii=False,indent=2)}
```

原生 shape 视觉取证：

'''
    for generation in shape_generations:
        report+=f"输出 {generation['output_tokens']}/{generation['max_new_tokens']} tokens；complete={generation['complete']}。\n\n```text\n{generation['content']}\n```\n\n"
    report+='事后检查：shape=oval 与图像轮廓一致，但 VLM 自然语言依据中的 “wider than it is tall” 与该裁剪的纵向延伸不一致。原始响应已保留；本轮仅将有来源的 shape 类别入库，不把这段描述当作实测长宽或方向。\n\n'
    report+=f'''SAM3 工具级验收：

```json
{json.dumps(probe,ensure_ascii=False,indent=2)}
```

若 SAM3 是独立工具探测，其掩码只作为适配器验收材料，不注入 Planner 的 extraction results 或图，主流程结果完全保留原生轨迹。

离线回归共 231 项通过，包含新增 8 项针对性检查。真实上游独立校验 passed={validation['passed']}；校验覆盖来源、预算、属性与图转换，不认证模型判断或检测召回完整性。开放词汇入口也不保证所有类别均能成功分割。

代码与验证材料：[本轮代码改动](../../../../output/upstream_migration/q0393_fixes_20261212_001/change.patch)、[离线回归日志](../../../../output/upstream_migration/q0393_fixes_20261212_001/regression_tests.log)、[汇总与完整路径](summary.json)、[独立校验](independent_validation.json)、[原生轨迹](run_001/samples/thinkgeo_q0393/upstream/trace.json)、[原生状态](run_001/report.json)、[SAM3 工具验收](sam3_tool_probe/report.json)。历史实验产物未改动。

![原图](original_q0393.png)
'''
    (BASE/'report.md').write_text(report)
    verify=read(VERIFY/'verification.json');verify['native_acceptance']=str(BASE/'report.md');verify['native_status']=status['status'];verify['sam3_tool_probe']=probe
    save(VERIFY/'verification.json',verify)
    print(json.dumps({'status':status['status'],'shapes':shape_text,'validation':validation,'sam3_probe':probe},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
