"""Prepare links and per-round facts from this run's independent review."""
from pathlib import Path
import json,sys
base=Path(__file__).resolve().parent
run=sys.argv[1]
def load(name):
    return json.loads((base/name).read_text())
review=load(run+'_review.json')
notes=load('notes.json')
titles={'0405':'飞行甲板上的飞机及相对正北的航向','0190':'右下停车场的深色与浅色车辆','0058':'住宅车道上的停放车辆与车型'}
references={'0405':'120°','0190':'深色 5 辆、浅色 3 辆','0058':'1 辆轿车、2 辆 SUV'}
rows=['# ThinkGeo 三题复测 · Planner 自主选区与 ZoomIn','',notes['summary'],'',
      '| 题号 | 上游状态 | 放大次数 | 取证次数 | 定位复核 | 任务所需证据 |',
      '|---|---|---:|---:|---|---|']
for key,rec in review.items():
    a=rec['counters']
    rows.append(f"| [q{key}](#q{key}) | {rec['status']} | {a['zoom_slots_used']} | {a['acquisition_slots_used']} | {len(rec['matches'])}/{len(rec['match_boxes'])} | {notes[key]['outcome']} |")
rows += ['','## 范围与评分','',
'本轮只运行 3 道上游题及已有 spatial_v2 构图校验。未调用下游 QA，未计算最终答案准确率。各题输入为未标注原图和原题，Planner 未收到参考答案、参考框或预选切片。参考区域仅用于报告复核。','',
'Qwen4-35B-A3B 的 Planner 开启 thinking（high），决策上限 4,096 token，上下文上限 24,576。自主感知保留原来的非思考模式。使用提示词引导选区和覆盖检查，未添加强制区域评估字段。每题最多 3 次取证、2 次独立放大，禁止连续放大。每次从原图取像，按比例缩放至长边最多 1,024 像素，放大倍率不超过 4 倍。后续 Planner 同看原图与最新切片。','',
'定位复核按原图坐标一对一匹配。q0405 和 q0058 使用题库工具记录中的参考框，IoU 至少 0.5。q0190 使用已有人工标记的 8 辆清晰车辆，IoU 至少 0.3，另记底边残缺目标。标记为人工近似框。框匹配只反映目标定位，不能验证航向、颜色或车型。选区覆盖率按参考框落入切片的面积比例计算，q0190 的选区参考为题库停车区域。','',
'本次同时启用了提示词引导、ZoomIn 和 Planner thinking，三题结果不能分离各项改动的独立贡献。','',
f'[实验配置](config.yaml) · [实际提示词](planner_roi.txt) · [独立复核数据]({run}_review.json) · [原生审计]({run}/validation.json) · [下游完整性]({run}/downstream_integrity.json) · [执行日志](inference_{run[-3:]}.log)','']
for key,rec in review.items():
    root=f"{run}/samples/thinkgeo_q{key}/upstream"
    rows.extend([f'## q{key}','',f"**{titles[key]}**　参考答案为{references[key]}。",'',
                 f"[未标注原图](inputs/images/q{key}.png) · [本轮轨迹]({root}/trace.json) · [状态]({root}/status.json)",'',
                 '| 轮次 | 图像数 | 思考 token | 决策 | 观测结果 |','|---:|---:|---:|---|---|'])
    for r in rec['rounds']:
        folder=f"{root}/round_{r['round']:02d}"
        action=r['action']
        if action=='perceive':
            action+=' '+r['args']['mode']
        result=r.get('error')
        if not result and 'roi' in r:
            coverage='、'.join(f'{x:.1%}' for x in r['region_coverage'])
            result=f"[切片]({folder}/zoom.png) {r['roi']}，参考区域覆盖 {coverage}"
        if not result and 'counts' in r:
            result=('局部图' if r['local'] else '全图')+'，'+('、'.join(f'{k} × {v}' for k,v in r['counts'].items()) or '未检出')
        if not result:
            result=rec['status'] if action=='finish' else '见逐轮记录'
        rows.append(f"| {r['round']} | {r['image_count']} | {r['thinking_tokens']} | [{action}]({folder}/audit.json) | {result} |")
    rows+=['',notes[key]['result'],'','### 错误原因概述' if notes[key].get('error') else '### 证据边界','',
           notes[key].get('error') or notes[key]['limit'],'']
(base/'report.md').write_text('\n'.join(rows)+'\n')
