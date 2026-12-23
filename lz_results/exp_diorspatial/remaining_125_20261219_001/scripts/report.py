"""Report assembly for the current DIOR upstream run. All paths relative to experiment."""
import os,sys,json,math,shutil,re,subprocess,traceback,csv,io,html
from pathlib import Path as P
from collections import Counter
from datetime import datetime
os.chdir(P(__file__).resolve().parents[1])
from evidence import *
selection=read('selection.json')
src=P(selection['source']).parent
rows={r['question_id']:r for r in selection['samples']}
batchof={k:b for b,keys in selection['batches'].items() for k in keys}
progress=read('progress.json')
ov=read('scripts/overrides.json') if P('scripts/overrides.json').exists() else {}
def write(p,s):
    p=P(p)
    if p.exists() and p.read_text()==s:return
    t=p.with_suffix('.new')
    t.write_text(s)
    t.replace(p)
def escape(s):
    return str(s).replace('\n',' ').replace('|','／').strip()
def figure(k,n=0):
    path=P('action_views')/(k+('_r'+str(n) if n else '')+'.png')
    if not path.exists() or path.stat().st_mtime<P('scripts/plot.cjs').stat().st_mtime:
        subprocess.run(['/usr/bin/node','scripts/plot.cjs',k,str(n)],check=True)
        tmp=path.with_suffix('.pending')
        subprocess.run(['scripts/render',str(path.with_suffix('.svg')),str(tmp)],check=True)
        tmp.replace(path)
    return str(path)
def errors(r):
    raw=str(r.get('error',''));stage=r.get('error_stage','')
    for pat,msg in [
    ('context exceeds','本轮输入加预留输出超过上下文上限，生成前被拦截，未返回新决策。'),
    ('terminate thinking','模型到达生成上限或提前结束，未形成可执行的决策。'),
    ('a valid HBB attempt','规划器未在当前视图先取得所需的水平框观测，补检请求被拒绝。'),('fallback is for missing','全图已有同类候选，补检模式未通过校验，没有增加对象。'),
    ('address declared','请求的属性未包含在已声明需求中，校验拒绝了这次属性取证。'),
    ('categories must match','请求了需求之外的旋转框类别，校验器未放行此次检测。'),
    ('SAM3 requires','分割缺少可绑定的原图水平框，未取得新的掩码。'),
    ('out of memory','显存不足，本轮请求中断。'),
    ('timed out','请求超时，本轮未能完成。'),
    ('timeout','执行超时，本轮未能完成。'),
    ('unsupported','请求涉及工具未支持的参数或类别，未取得所需证据。'),
    ('ZoomIn unavailable','本轮不允许继续放大图像，未生成新视图。'),
    ('evidence is incomplete','需求中仍有属性未取齐，结束请求被拒绝。')]:
        if pat.lower() in raw.lower():return msg
    label={'decision_validation':'决策校验','perception_validation':'属性请求校验','tool_execution':'工具调用','perception_execution':'视觉取证','decision':'生成决策'}.get(stage,'执行')
    return label+'未通过，未能按请求取得新证据。'+escape(raw[:160])
def report_case(k):
    row=rows[k];d=P(k);state=read(d/'status.json');ok=state['status']=='completed'
    fn='extraction_results.json' if ok else 'extraction_results.partial.json'
    ex=read(d/fn);obs=ex['objects'];rounds=read(d/'trace.json')['rounds']
    u=d/'upstream';real=('../'+batchof[k]+'/run_001/samples/'+row['sample_id']+'/upstream')
    image=d/read(d/'input.json')['image']
    sd=src/'samples'/row['sample_id']
    assert row['question']==read(sd/'question.json')['query']==read(u/'request.json')['question']
    if not (d/'reference.json').exists():shutil.copyfile(sd/'answer.json',d/'reference.json')
    ref=read(d/'reference.json');L=read(sd/'labels.json')['source_labels']
    if 'expression' in L or k.startswith('center-'):
        if not (d/'reference_labels.json').exists():shutil.copyfile(sd/'labels.json',d/'reference_labels.json')
    gt=ref['answer']
    reference=read(src/'graphs/reviewed_hbb_obb_geometry_v4/graphs'/image.with_suffix('.json').name)['E'] if k.startswith('center-') else []
    view=figure(k);why='';detail='';actions=[];nonempty=0;problems=[]
    last_obs=max([r['round'] for r in rounds if r.get('execution')=='observed' and not r.get('view')] or [0])
    for r in rounds:
        j=r['round'];decision=r.get('decision') or {};arg=decision.get('arguments') or {}
        action=decision.get('name') or decision.get('action')
        req=decision.get('requirements')
        if req:nonempty+=1
        reqs='<br>'.join('`'+escape(z['category'])+'` → '+', '.join('`'+escape(att)+'`' for att in z['attributes']) for z in (req or [])) or ('未生成' if not decision else '空列表')
        step=f'round_{j:02d}'
        path=u/step
        url=real+'/'+step+'/audit.json'
        label='`'+action+'`' if action else '未执行'
        if action=='perceive':label+='（属性）' if arg.get('mode')=='attributes' else '（补检）'
        if r.get('read_only'):label+='（只读）'
        if r.get('error'):
            note=errors(r)
            problems.append(f'第 {j} 轮'+note)
            if action:label+='（未通过）'
        elif action=='zoom_in' and r.get('view'):
            z=r['view']
            note=f'放大原图区域 `{z["original_xyxy"]}`，得到 {z["width"]} × {z["height"]} 像素视图。'
            url=real+'/'+step+'/'+P(z['path']).name
        elif action=='finish':
            note=('规划器确认已声明的需求齐全，结束取证。' if ok else '规划器报告证据仍不足，保留部分结果。')
            if decision.get('reason'):note+=' '+escape(decision['reason'])
        else:
            if j==last_obs:url=view
            elif (d/(step+'.json')).exists():url=figure(k,j)
            if (path/'observation.json').exists():
                det=read(path/'observation.json').get('detections',[])
                prefix='局部检测映射到原图后' if any(t.get('view') for t in rounds[:j-1]) else '全图检测'
                if action=='segment_objects':
                    note='按已检测的水平框分割，返回 '+str(len(det))+' 份实例结果。'
                    if det and len(det)<=5 and all('area_px2' in v for v in det):note+='面积为 '+'、'.join(str(v['area_px2']) for v in det)+' 平方像素。'
                else:
                    note=prefix+'返回 '+summary(det)+'。'
                    if arg.get('conf') is not None:note+=f'本次阈值为 {arg["conf"]}。'
                note+=' [观测]('+real+'/'+step+'/observation.json)'
            elif action=='perceive':
                res=r.get('perception_results') or {}
                if arg.get('mode')=='attributes':
                    note='对 '+str(len(arg.get('object_ids',[])))+' 个对象查询 '+'、'.join(arg.get('attributes',[]))+'。'
                    if isinstance(res,dict) and 'successful' in res:note+=f'成功 {len(res["successful"])} 个，失败 {len(res["failed"])} 个。'
                else:note='视觉补检 '+ '、'.join(name(c) for c in arg.get('categories',[]))+'。'
                if (path/'perception').exists():note+=' [视觉记录]('+real+'/'+step+'/perception/)'
            else:note=escape(decision.get('reason','已执行。'))
        if not P(url).exists():url=real+'/trace.json'
        actions.append(f'| [第 {j} 轮]({url}) | {label} | {reqs} | {note} |')
    if ok:
        cl,detail,why=review(k,obs,L,gt,reference)
    else:
        cl='未构图'
        if rounds[-1].get('failed_finish_accepted'):
            why='取证机会用完后，规划器在只读结束判断中明确指出，'+escape(rounds[-1]['decision'].get('reason','缺少题目所需证据。'))
        else:
            why='最终没有通过结束校验，程序只保存了部分提取结果。'
        detail='上游未能确认取证完成。'
    if k in ov:
        override=ov[k]
        cl=override.get('class',cl);detail=override.get('detail',detail);why=override.get('reason',why)
    if problems:
        why=''.join(problems)+' '+why
        if cl=='相符':why+='后续已有证据足以复核目标，本次局部失败没有改变复核结论。'
    if cl=='证据不足':
        at='、'.join(dict.fromkeys(a for q in state['requirements'] for a in q['attributes']))
        why='规划器最终声明的属性为 '+at+'。'+why+'因此即使程序接受结束，题目的筛选或测量条件仍未得到验证。'
    if cl=='不相符':
        why='根据本轮定位和属性记录复核，'+why
    evidence=summary(obs)+'。'
    if len(obs)==0:evidence='没有形成可用的对象记录。'
    attrs=[]
    for v in obs:
        a=v['attributes'];vals=[f'{field}={a[field]}' for field in ['color','fuselage_color','shape','visible_condition','part_colors.tail'] if a.get(field) is not None]
        if vals:attrs.append(ident(v)+' 号 '+', '.join(vals))
    if attrs:evidence+='外观记录为 '+'，'.join(attrs[:10])+(' 等' if len(attrs)>10 else '')+'。'
    status=f'已[构图]({k}/graph.json)，保留 ' if ok else '未构图，部分结果中有 '
    if not obs:status='未构图。'
    question=row['question']
    chinese=tr(k,L)
    gt_text=scalar(gt)
    short=(detail.split('。')[0] or cl).replace('**','')
    if k.startswith('center-'):short=chinese
    md=f"""## {k}

**原题**　{question}

**中文**　{chinese}

<a href="{image}"><img src="{image}" alt="{k} 原图" width="33%"></a> <a href="{view}"><img src="{view}" alt="{k} 动作结果" width="65%"></a>

- **[参考答案]({k}/reference.json)**　{gt_text}。
- **[实际结果（{cl}）]({k}/{fn})**　{status}{evidence}{detail}未进入下游。
"""
    if why.strip():
        md+='\n**错误原因概述**\n\n'+why.strip()+'\n'
    md+=f"""
| 轮次 | 执行动作 | [requirements]({real}/trace.json) | 本轮结果 |
|---|---|---|---|
"""+'\n'.join(actions)+'\n'
    return dict(id=k,classification=cl,completed=ok,question=question,translation=chinese,reference=gt_text,actual=detail,reason=why,elapsed=state['elapsed_seconds'],rounds=len(actions),nonempty=nonempty,objects=len(obs),file=f'{k}/{fn}',md=md)

cases=[];issues={}
for k in progress['cases']:
    try:cases.append(report_case(k))
    except Exception as e:
        traceback.print_exc()
        issues[k]=repr(e)
complete=progress['finished']==len(rows) and len(progress['closed_batches'])==len(selection['batches']) and not issues
group={category:[c for c in cases if c['classification']==category] for category in ('相符','不相符','证据不足','未构图')}
count=len(cases);ok=sum(c['completed'] for c in cases);steps=sum(c['rounds'] for c in cases);filled=sum(c['nonempty'] for c in cases)
stamp=datetime.now().astimezone().strftime('%Y-%m-%d %H:%M %Z')
status='已完成' if complete else '运行中'
counts='，'.join(str(len(v))+' 题'+cat for cat,v in group.items())
header=f"""# DIOR Spatial77 上游复盘｜剩余 125 题

**{status} · 已归档 {progress['finished']}/125 题，已复核 {count} 题，其中 {ok} 题成功构图。** 共记录 {steps} 轮决策，其中 {filled} 轮返回非空 `requirements`。本轮只运行上游，未进入下游。

**证据复核**　{counts}。分类依据本轮最终候选及其可用属性，未将复核计算计作模型的端到端答案。更新于 {stamp}。

[抽题清单](selection.json) · [逐题汇总表](summary.csv) · [运行进度](progress.json) · [原始批次记录](#批次记录)

"""
for cat,entries in group.items():
    if not entries:continue
    header+=f'- **{cat}（{len(entries)}）**　'+' · '.join(f'[{c["id"]}](#{c["id"].lower()})' for c in entries)+'\n'
header+="""
**读表说明**　按题号点击查看原题、译文、参考答案和动作记录。各题的“实际结果”链接至未经改写的提取文件。点击 `requirements` 查看原始动作轨迹，表中声明按规划器输出顺序排列。未生成决策与空需求分别记录。取证失败的题保留部分结果和失败轮次。

**看图说明**　左侧为原图，右侧为最终动作图，点击可放大。图中 01 表示本轮对象 `o001`，编号与题库相互独立。实线表示检测框，圆点表示中心，旋转框内虚线表示无向长轴，半透明色块表示实测掩码。多轮取证可点击轮次查看当轮结果或原始记录。C36 和 C37 的分界线仅供复核。颜色与标签用于辨认候选，未删去误检对象。

<details>
<summary>运行配置、复核方法与原始记录</summary>

从 DIOR Spatial77 的 138 个公开输入中，按完整样本 ID 排除[第一轮 3 题](../report.md)与[第二轮 10 题](../batch_010_20261218_001/report.md)，包括前一轮未构图的 C04。其余 125 题来自 55 张图像，同图不同题各自重新推理。上游仅使用原题与原图，报告在逐题推理结束后读取题库参考答案及题意标注。各题参考文件保留原始审核状态。

沿用 Qwen4-35B-A3B 与 `react_extraction_zoom_thinking.yaml`，开启思考和局部放大，复用常驻模型。输入 800 × 800 像素，决策预览长边上限 1,024 像素，上下文上限 32,768 个 token，决策与视觉属性输出上限分别为 8,192 和 1,024 个 token。每题最多三次取证、两次放大和一次只读结束判断。物理 GPU 为 3、7、1、5、6、4，工具使用 GPU 7。沿用 `spatial_v2` 和 `spatial_answers_v2`。项目内置校验检查证据来源与构图一致性，不判断实际检测是否正确。

复核只使用本轮输出。位置与 `dist_center_px` 使用原图水平框中点，缺少原生水平框时使用旋转框外接框或已观测的定位框。长轴取旋转框。面积、覆盖、包含和重叠使用掩码，面积筛选后回到同一对象的定位框。停靠归属须有实际观测。定位框一一匹配，报告按 IoU ≥ 0.50 且数量一致判为相符，明确要求顺序时另核对顺序。0.50 是本报告的复核口径。数值按题目精度比较，未明确要求近似的整数按原值比较。缺少区分对象所需的属性时列为证据不足，未通过取证结束判断的题单列为未构图。

[常驻会话说明](../resident/README.md) · [模型加载记录](../resident/runtime/runtime.json) · [批次调度日志](monitor.log) · [逐题复核记录](summary.json)

</details>

## 批次记录

| 批次 | 归档题数 | 构图 | 运行记录 | 项目校验 |
|---|---:|---:|---|---|
"""
for i,(b,keys) in enumerate(selection['batches'].items(),1):
    p=P('..')/b
    links=' · '.join(f'[{title}]({p}/{f})' for f,title in [('selection.json','输入'),('inference.log','日志'),('run_001/config.json','配置'),('run_001/source_sha256.json','源码哈希'),('run_001/report.json','状态'),('execution.json','运行时间')] if (p/f).is_file())
    batch_cases=[c for c in cases if c['id'] in keys]
    check=p/'run_001/validation.json'
    valid=('通过' if read(check)['passed'] else '有错误') if check.exists() else None
    info=f'[{valid}]({check})' if valid else '待校验'
    header+=f'| {i:02} | {sum(k in progress["cases"] for k in keys)}/{len(keys)} | {sum(c["completed"] for c in batch_cases)} | {links or "待运行"} | {info} |\n'
if issues:header+='\n待补充复核的题号为 '+'、'.join(issues)+'。\n'
details='\n'.join(c['md'] for c in cases)
md=header+'\n'+details
entries=[{k:v for k,v in c.items() if k!='md'} for c in cases]
data=dict(updated=stamp,complete=complete,expected=len(rows),reviewed=count,constructed=ok,decisions=steps,nonempty=filled,classes={k:len(v) for k,v in group.items()},issues=issues,cases=entries)
write('summary.json',json.dumps(data,ensure_ascii=False,indent=2)+'\n')
out=io.StringIO()
csvfile=csv.writer(out)
csvfile.writerow(['题号','成功构图','证据复核','候选数','决策轮次','秒数','原题','中文译文','参考答案','实际结果','错误原因概述','提取文件'])
for c in entries:csvfile.writerow([c[x] for x in 'id completed classification objects rounds elapsed question translation reference actual reason file'.split()])
write('summary.csv','\ufeff'+out.getvalue())
write('report.md',md)
anchors=['#'+c['id'].lower() for c in cases]+['#批次记录']
links=[a or b for a,b in re.findall(r'\]\(([^)]+)\)|(?:href|src)="([^"]+)"',md)]
broken=[url for url in links if not (url in anchors or P(url).exists())]
write('report_checks.json',json.dumps(dict(reviewed=count,links=len(links),broken=broken,errors=issues,decisions=steps,rows=len(re.findall(r'^\| \[第 ',md,re.M))),ensure_ascii=False,indent=2)+'\n')
print(stamp,'REPORT',count,ok,'errors',issues,'broken links',broken[:3],flush=True)
if complete and broken:raise ValueError(broken)

