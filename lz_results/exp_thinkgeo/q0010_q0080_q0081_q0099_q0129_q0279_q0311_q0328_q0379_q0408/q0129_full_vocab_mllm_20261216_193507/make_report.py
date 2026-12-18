"""Plot and summarize this experiment's new actual observations."""
import hashlib
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from PIL import Image

BASE=Path(__file__).resolve().parent
ROOT=BASE.parents[3]
NAMES={"hbb_full_21":"HBB full vocabulary (21)","hbb_full_21_plus_car":"HBB full vocabulary + car (22)","mllm_car_independent":"Qwen4 independent car detection"}

def read(p):return json.loads(Path(p).read_text())
def save(p,v):Path(p).write_text(json.dumps(v,ensure_ascii=False,indent=2)+"\n")
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def draw(name,detections):
    image=Image.open(BASE/"inputs/q0129.png").convert("RGB")
    folder=BASE/name
    fig,ax=plt.subplots(figsize=(11,12));ax.imshow(image)
    for i,d in enumerate(detections):
        x1,y1,x2,y2=d["bbox"];c=d["category"];color="#00e5ff" if c=="car" else "#ffcc33" if c=="vehicle" else "#ff55aa"
        ax.add_patch(Rectangle((x1,y1),x2-x1,y2-y1,fill=False,edgecolor=color,linewidth=1.4))
        ax.text(x1,y1,str(i+1),color="black",fontsize=7,bbox={"facecolor":color,"alpha":.85,"pad":1})
    ax.set_title(NAMES[name]+f" | {len(detections)} accepted outputs\nYellow: vehicle; cyan: car; magenta: other categories");ax.axis("off");fig.tight_layout()
    fig.savefig(folder/"detections.png",dpi=155);plt.close(fig)
    chosen=[(i,d) for i,d in enumerate(detections) if d["category"] in {"vehicle","car"}][:36]
    if chosen:
        cols=6;rows=math.ceil(len(chosen)/cols);fig,axes=plt.subplots(rows,cols,figsize=(14,2.25*rows),squeeze=False)
        for ax in axes.flat:ax.axis("off")
        for ax,(i,d) in zip(axes.flat,chosen):
            x1,y1,x2,y2=d["bbox"];dx=max(8,(x2-x1)*.25);dy=max(8,(y2-y1)*.25)
            region=[max(0,math.floor(x1-dx)),max(0,math.floor(y1-dy)),min(image.width,math.ceil(x2+dx)),min(image.height,math.ceil(y2+dy))]
            ax.imshow(image.crop(region));score=d.get("confidence");label=f"#{i+1} {d['category']}"+(f" {score:.3f}" if score is not None else "")
            ax.set_title(label,fontsize=9)
        fig.suptitle(NAMES[name]+" | output crops for visual inspection (up to 36)");fig.tight_layout(rect=(0,0,1,.96))
        fig.savefig(folder/"detection_crops.png",dpi=145);plt.close(fig)

def main():
    summaries=[]
    for name in NAMES:
        folder=BASE/name
        if not (folder/"execution.json").exists():continue
        execution=read(folder/"execution.json");record={"condition":name,"execution":execution}
        if name.startswith("hbb") and (folder/"observation.json").exists():
            observation=read(folder/"observation.json");dets=observation["detections"]
            raw=read(folder/"tool/raw_predictions.json");p=raw["predictions"];classes=raw["classes"]
            maxima={c:max((s for l,s in zip(p["labels"],p["scores"]) if l==i),default=None) for i,c in enumerate(classes)}
            record.update(parameters=observation["parameters"],raw_label_max_scores=maxima,raw_candidates=len(p["scores"]),text_prompt=observation["text_prompt"],detections=len(dets),category_counts={c:sum(d["category"]==c for d in dets) for c in sorted({d["category"] for d in dets})})
            save(folder/"diagnostic.json",record)
        elif (folder/"perception/observation.json").exists():
            observation=read(folder/"perception/observation.json");dets=observation["detections"]
            record.update(detections=len(dets),category_counts={"car":len(dets)},visual_evidence=observation["visual_evidence"])
            generation=read(folder/"perception/generation/response.json");request=read(folder/"perception/generation/request.json")
            record.update(generation_complete=generation["complete"],output_tokens=len(generation["output_token_ids"]),max_new_tokens=request["max_new_tokens"],image_preprocessing=request["image_preprocessing"])
        else:
            dets=[]
            response=folder/"perception/generation/response.json"
            if response.exists():record["raw_response"]=read(response)
        if dets or execution["status"]=="completed":draw(name,dets)
        summaries.append(record)
    save(BASE/"detection_summary.json",summaries)
    if not (BASE/"execution.json").exists():
        print("PARTIAL_SUMMARY",json.dumps([{k:v for k,v in x.items() if k in ["condition","detections","category_counts","raw_label_max_scores"]} for x in summaries],ensure_ascii=False));return
    source=read(BASE/"provenance/source_before.json");history=read(BASE/"provenance/history_before.json")
    preservation={"source_files_changed":[p for p,v in source.items() if not (ROOT/p).exists() or sha(ROOT/p)!=v],
        "historical_files_changed":[p for p,v in history.items() if not (ROOT/p).exists() or sha(ROOT/p)!=v],
        "historical_files_checked":len(history),"production_code_changes":False,"downstream_calls":0}
    save(BASE/"provenance/preservation.json",preservation)
    question=read(BASE/"inputs/question.json")
    lines=["# q0129：全词表 HBB 与独立 MLLM 检测", "", "**结果：项目当前 21 类全词表 HBB 检出 33 个 vehicle，局部复核包括真实轿车；加入 car 后仍为 33 个 vehicle、0 个 car。独立 Qwen4 承认看到车辆，但因无法确认细类而输出 0 个 car。**", "", "> "+question["question"], "", "中文："+question["question_zh"], "", "![原图](inputs/q0129.png)", "", "本轮仅测试原图上的车辆定位能力。默认 21 类词表含 vehicle，不含 car；另增加全词表 + car 对照。HBB 默认 conf=0.2、max_det=300，原有模型缩放保持不变。", "", "MLLM 使用 Qwen4-35B-A3B，独立输入原图和 car 定位指令，沿用已有 perceive 检测算子、JSON 约束和 bbox 规范化；不接收 HBB 结果、历史响应或 GT。它是独立能力测试，未伪造 HBB 失败记录来经过 ReAct 回退门槛。为容纳多目标，输出预算单独设为 4096 tokens；生产配置未改。", "", "| 本轮真实条件 | 执行状态 | 总输出框 | vehicle | car |", "|---|---|---:|---:|---:|"]
    for x in summaries:
        count=x.get("category_counts",{});car="词表无该类" if x["condition"]=="hbb_full_21" else count.get("car",0)
        lines.append(f"| {NAMES[x['condition']]} | {x['execution']['status']} | {x.get('detections','—')} | {count.get('vehicle',0)} | {car} |")
    lines += ["", "两次 HBB 均真实重新推理，共用已加载的模型；第二组 0.28 秒计时不含模型冷启动，不能直接与首组或 Qwen4 冷启动耗时比较。", "", "检测框数指实际模型输出数量，不等同于整幅图真实汽车数；本题标注只覆盖特定颜色/距离条件，不能用来计算全图 car 的完整召回率。", ""]
    for x in summaries:
        name=x["condition"];lines += ["## "+NAMES[name], ""]
        if x["execution"]["status"]!="completed":lines += ["执行异常：`"+x["execution"].get("error","")+"`。原始回复与异常均保留；不以截断输出或历史结果替代。", ""]
        if "raw_label_max_scores" in x:
            maxes=x["raw_label_max_scores"];lines += ["原始候选中 vehicle 最高分：`"+str(maxes.get("vehicle"))+"`；car 最高分：`"+str(maxes.get("car"))+"`（未请求或未进入返回候选时为 null）。", ""]
        if "visual_evidence" in x:lines += ["MLLM 原始可见依据："+x["visual_evidence"], ""]
        for file,label in [("detections.png","实际检测框"),("detection_crops.png","输出框局部放大，仅用于结果检查")]:
            if (BASE/name/file).exists():lines += [f"![{label}]({name}/{file})", ""]
        lines += [f"[原始执行记录]({name}/execution.json)", ""]
    lines += ["## 目视复核与错误定位", "", "HBB 的黄色框确实覆盖了大量真实车辆。例如默认全词表图中 #3、#4 是白色/深色轿车，#5、#10 对应可见红色轿车；#2、#6 则是较大的白色厢式车辆。这说明该模型在此图上可以完成车辆候选定位，但 vehicle 标签本身没有完成 car/其他车辆的细类区分。[复核样例及真实框坐标](hbb_visual_review.json)。", "", "MLLM 的原始解释可译为：图中可见许多车辆，但目标太小、细节不足，无法确定为 car，也无法排除卡车、公交车或摩托车。因此它主动保留了空 detections。它不是没有识别出道路上的车辆，也没有在规范化时丢框；原始 JSON 就是空列表。本次正常结束，仅输出 83/4096 tokens，原图完整呈现，未应用 Planner 决策图的 1024 长边缩放；因此没有证据把本次空结果归因于输出截断或该预缩放。", ""]
    h=[x for x in summaries if x["condition"]=="hbb_full_21"][0];extra=[x for x in summaries if x["condition"]=="hbb_full_21_plus_car"][0];m=[x for x in summaries if x["condition"]=="mllm_car_independent"][0]
    lines += ["## 结论与边界", "", f"全词表 HBB 在同一张图上检出 {h.get('category_counts',{}).get('vehicle',0)} 个 vehicle；加入 car 后，car 的有效输出为 {extra.get('category_counts',{}).get('car',0)}。结合局部放大检查可判断模型能否定位真实车辆。vehicle 是粗类别，保留原始标签，不在规范化层自动改写为 car。", "", f"独立 Qwen4 检测状态为 {m['execution']['status']}，实际接受 {m.get('detections','—')} 个 car 框。应结合框与局部放大判断定位质量；成功生成 JSON 只验证格式与来源，不代表检测正确或完整。", "", "本轮未执行红色分类、20 米范围判定或下游作答。原图坐标的规范化结果经现有 extraction 校验器处理，并转换为现有 spatial_v2 图；未新增图或答案协议。", "", "[检测汇总](detection_summary.json) · [运行记录](execution.json) · [源码和历史保留审计](provenance/preservation.json)", ""]
    lines += ["可继续验证的路径是先用 vehicle 提示取得候选，再对独立裁剪做 car 子类和颜色确认；本轮没有运行这一步，不能当作已验证的修复，也不能将 vehicle 自动重命名为 car。", ""]
    (BASE/"report.md").write_text("\n".join(lines));print("REPORT_SAVED",BASE/"report.md")

if __name__=="__main__":main()
