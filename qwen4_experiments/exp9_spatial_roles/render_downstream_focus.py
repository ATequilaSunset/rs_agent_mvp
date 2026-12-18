"""A self-contained visual review for the four live downstream cases."""
import base64
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ESC = html.escape
CSS = """
:root {--ink:#182f41;--soft:#516779;--teal:#006d61;--blue:#0066c7;--orange:#b94d06;--accent:#6c3c99}
* {box-sizing:border-box} body {margin:0;background:#f5f7f8;color:var(--ink);font:16px/1.7 system-ui,'Microsoft YaHei',sans-serif}
main {width:min(1240px,95%);margin:32px auto} h1,h2,p {margin:0 0 10px} h1 {font-size:clamp(24px,4vw,35px)}
h2 {font-size:22px} small,footer {color:var(--soft);font-size:14px} a {color:#006a78;text-underline-offset:4px}
header,article {background:white;border:1px solid #dbe3e6;border-radius:15px;padding:clamp(14px,2vw,28px);margin-bottom:18px}
header {border-top:5px solid var(--teal)} .stats {display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:20px 0}
.metric{background:#eff7f6;padding:12px 16px;border-radius:9px}.metric b {font-size:25px;display:block;color:var(--teal)}
nav {display:flex;flex-wrap:wrap;gap:10px;margin:12px 0 2px} nav a {text-decoration:none;background:#e7eef3;border-radius:5px;padding:5px 10px;color:#244660}
.grid {display:grid;align-items:start;grid-template-columns:minmax(0,1fr) minmax(0,1.12fr);gap:24px}
svg {width:100%;display:block;border-radius:10px} .title {display:flex;align-items:baseline;gap:10px;flex-wrap:wrap}
.chip {padding:2px 8px;border-radius:5px;background:#ebeff4;font-size:14px}
.check {color:#006d61;font-weight:650}.fail {color:#a52c26;font-weight:650}
.query {font-size:18px;font-weight:500;margin-bottom:18px}
table {border-collapse:collapse;width:100%;font-size:15px}td,th {padding:6px 5px;text-align:left;border-bottom:1px solid #e0e7e9}
th{color:var(--soft);font-weight:500;white-space:nowrap} td {overflow-wrap:anywhere}
.toggle {display:flex;gap:7px;flex-wrap:wrap;margin-bottom:10px}
button {cursor:pointer;font:inherit;font-size:14px;border:1px solid #bacad1;color:#254655;background:#fff;border-radius:5px;padding:4px 10px}
button[aria-pressed=true] {color:white;background:#1a445e;border-color:#1a445e}
ol {padding-inline-start:22px} li {padding:2px 0} details {font-size:14px;margin-top:10px}
summary {cursor:pointer;color:#006d61} code {overflow-wrap:anywhere}
.legend {display:flex;flex-wrap:wrap;gap:4px 18px;margin-top:8px;font-size:14px}
article[data-layer=actual] .ref,article[data-layer=ref] .actual,article[data-layer=none] .overlay {display:none}
@media(max-width:840px){.grid{grid-template-columns:1fr}.stats{grid-template-columns:repeat(2,1fr)}main{width:96%}td,th{font-size:14px} }
"""
JS = """
document.querySelectorAll("button").forEach(btn=>btn.addEventListener("click",()=>{
 const panel=btn.closest("article");
 panel.dataset.layer=btn.dataset.value;
 panel.querySelectorAll("button").forEach(b=>b.setAttribute("aria-pressed",String(b===btn)));
}));
"""


def fmt(value):
    if value is None:
        return "无有效作答"
    if isinstance(value,list):
        return "、".join(value) or "无"
    if isinstance(value,dict):
        return "　".join(f"{k}={v}" for k,v in value.items()) or "未绑定"
    return str(value)


def grade(ok):
    return '<span class="check">通过</span>' if ok else '<span class="fail">待查</span>'


def overlay(nodes, roles, targets, name):
    boxes, tags, placed = [], [], []
    for node in nodes:
        i = node["id"]
        role = next((r for r,oid in roles.items() if oid == i),None)
        if role is None and i not in targets:
            continue
        color = {"L1":"#0072ce","L2":"#823da9"}.get(role,"#c34f00")
        label = (role + " " if role else "") + i
        left,top,right,bottom = node["bbox"]
        w,h = right-left,bottom-top
        tw = 94 if role else 64
        tx = max(1,min(799-tw,left))
        ty = top-29 if top>=29 else bottom+3
        for alt in [ty, bottom+3, top-57, bottom+31]:
            if 0 <= alt <= 773 and all(alt+26 <= y or alt >= y+26 or tx+tw <= x or tx >= x+width for x,y,width in placed):
                ty=alt
                break
        placed.append((tx,ty,tw))
        boxes.append(f'<rect x="{left}" y="{top}" width="{w}" height="{h}" stroke="white" stroke-width="6" fill="none"/>'
                     f'<rect x="{left}" y="{top}" width="{w}" height="{h}" stroke="{color}" stroke-width="4" fill="none"/>')
        tags.append(f'<rect x="{tx}" y="{ty}" width="{tw}" height="26" rx="3" fill="{color}"/>'
                    f'<text x="{tx+7}" y="{ty+20}" fill="white" font-size="20" font-weight="bold" font-family="monospace">{label}</text>')
    return f'<g class="overlay {name}">' + ''.join(boxes+tags) + '</g>'


def review_panel(run,r):
    base = f'C_optimized/samples/{r["sample_id"]}'
    nodes = json.loads((run/base/"input_record.json").read_text())["TEXT"]["E"]
    jpg = base64.b64encode((ROOT/r["image_path"]).read_bytes()).decode("ascii")
    img = ('<svg viewBox="0 0 800 800" role="img" aria-label="图上对照绑定地标和目标">'
           f'<image width="800" height="800" href="data:image/jpeg;base64,{jpg}"/>'
           +overlay(nodes,r["bound"],r["reported_ids"],"actual")
           +overlay(nodes,r["expected_roles"],r["expected_ids"],"ref")+'</svg>')
    tabs = ''.join(f'<button aria-pressed="{str(i==0).lower()}" data-value="{layer}">{s}</button>'
                   for i,(layer,s) in enumerate([("actual","模型结果"),("ref","几何复核"),("none","原图")]))
    facts = ''.join(f'<tr><td>{f["subject"]}</td><td>{f["relation"]}</td><td>{f["object"]}</td>'
                    f'<td>{grade(f["retained"])}</td></tr>' for f in r["required_facts"])
    steps = ''.join(f'<li>{ESC(s)}</li>' for s in r["explanation"])
    err = '<p class="fail">'+ESC(r["error"])+'</p>' if r["error"] else ""
    transitions = "　".join(f'{k} {len(v["received"])}/{len(v["expected"])}' for k,v in r["role_candidates"].items())
    review = [("地标绑定", r["bound"], r["expected_roles"], r["binding_ok"]),
              ("答案",r["answer"],r["expected_answer"],r["answer_ok"]),
              ("目标或见证",r["reported_ids"],r["expected_ids"],r["witness_ok"])]
    scores = "".join(f'<tr><th>{k}</th><td>{ESC(fmt(a))}</td><td>{ESC(fmt(b))}</td><td>{grade(ok)}</td></tr>'
                     for k,a,b,ok in review)
    note = {"13930":"Pilot27 参考草稿","14431":"Center50 标注"}.get(r["image_id"],"补充题 · XML 几何复核")
    return f"""
<article id="i{r['image_id']}" data-layer="actual">
<div class="title"><h2>{r['label']}</h2><span class="chip">{note}</span></div>
<p class="query">{ESC(r['question'])}</p>
<div class="grid"><div>
<div class="toggle">{tabs}</div>{img}
<div class="legend"><b style="color:var(--blue)">L1 第一地标</b><b style="color:var(--accent)">L2 第二地标</b><b style="color:var(--orange)">目标或计数见证</b></div>
<small>图像仅用于人工审核。下游接收空间图与问题，未接收图像。</small></div>
<div>
<table><thead><tr><th>核对项</th><th>模型</th><th>参考</th><th>结果</th></tr></thead>{scores}</table>
<ol>{steps}</ol>{err}
<p><b>地标候选</b>　{transitions}<br>
<b>原证据校验</b>　{grade(r['evidence_status']=='passed')}　 ·　 <b>独立距离排名复核</b>　{grade(r['ranking_ok'])}</p>
<p><b>关系筛选</b>　{r['original']:,} → {fmt(r['kept'])} 条，关键事实保留 {r['retained']}/{r['required']}。<br>
<b>输入 token</b>　全图估算 {r['tokens_full']:,}，实际两步 {r['tokens_step1']:,} + {r['tokens_step2']:,}。</p>
<details><summary>展开按题意核对的关系</summary>
<table><tr><th>主体</th><th>关系</th><th>参照</th><th>保留</th></tr>{facts}</table></details>
<small><a href="{base}/locator_validation.json">地标校验</a>　<a href="{base}/projection_audit.json">子图筛选</a>　<a href="{base}/result.json">本题记录</a></small>
</div></div></article>"""

def render(run, rows):
    def rate(field, group=rows):
        return f"{sum(bool(r[field]) for r in group)}/{len(group)}"
    public = [r for r in rows if r["public"]]
    extra = [r for r in rows if not r["public"]]
    metrics = [("原题答案匹配", rate("answer_ok",public)),("补充题答案匹配",rate("answer_ok",extra)),
               ("地标绑定整题正确", rate("binding_ok")), ("关键关系保留完整",rate("projection_ok"))]
    stats = "".join(f'<div class="metric">{k}<b>{v}</b></div>' for k,v in metrics)
    nav = "".join(f'<a href="#i{r["image_id"]}">{r["label"]}</a>' for r in rows)
    panels = "".join(review_panel(run,r) for r in rows)
    about = ("两道原题按项目评分。其中 SR24 参照 Pilot27 草稿，14431 使用 Center50 标注。"
             "两道补充题把已有问法用于其他 DIOR 影像，按 XML 几何复核，以不同分母单列。")
    method = ("复核从完整 GT 图的框中心和旋转框四角计算。第一步核对候选和地标，第二步核对实际请求的边、"
              "目标 ID 与答案。方向允许等价反向边，中心距离及无向长轴夹角允许交换端点。"
              "关键关系是完成每题需要核对的事实，不要求模型逐条引用所有排除项。")
    caveat = ("本轮只验证这 4 题。两道球场题中，篮球场上方的网球场全都符合平行条件，尚未覆盖排除非平行对象的情形。"
              "没有重跑上游、全图直答或其他模型。全图输入 token 由同一分词器估算，"
              "不能据此判断筛选前后准确率有无变化。")
    title = "下游专项验证 · 地标绑定、多跳推理与子图筛选"
    page = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>{CSS}</style></head><body><main>
<header><small>EXP9　/　Qwen4-35B-A3B　/　C_optimized　/　DIOR GT</small>
<h1>{title}</h1><p>{about}</p>
<div class="stats">{stats}</div><nav>{nav}</nav></header>{panels}
<footer><p>{method}</p><p>{caveat}</p>
<a href="focus_audit.json">逐条关系记录</a>　<a href="benchmark_evaluation.json">原题评分</a>　<a href="summary.json">推理汇总</a></footer>
</main><script>{JS}</script></body></html>"""
    (run/"index.html").write_text(page, encoding="utf-8")
    md = ["# " + title, "", "[逐题看图](index.html) · [复核数据](focus_audit.json) · [原题评分](benchmark_evaluation.json) · [运行汇总](summary.json)", "",
          "Qwen4-35B-A3B 沿用 Exp9 C_optimized 分步流程。只输入问题和 DIOR XML 标注生成的完整 spatial_v2 图，未向模型提供参考答案或原始图像。", "",
          about, "", "，".join(f"{k} **{v}**" for k,v in metrics)+"。", "",
          f"独立距离排名复核 **{rate('ranking_ok')}**，目标或计数见证集合复核 **{rate('witness_ok')}**。"
          "原证据校验器没有认证候选选择的完整性和距离排名。球场题检查第二地标是否最近，风机题检查中间对象是否最近，船舶题检查是否完整选中最远三艘。", "",
          "| 样例 | 地标绑定 | 预测 / 参考 | 原边 → 保留 | 关键事实 | 证据 |",
          "|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f'| [{r["label"]}](index.html#i{r["image_id"]}) | {fmt(r["bound"])} | {fmt(r["answer"])} / {fmt(r["expected_answer"])} | {r["original"]} → {fmt(r["kept"])} | {r["retained"]}/{r["required"]} | {r["evidence_status"]} |')
    md.extend(["",method,""])
    for r in rows:
        md.extend(["## "+r["label"],"","> "+r["question"],""]+["- "+s for s in r["explanation"]])
        md.extend([f'- 参考对象为 {fmt(r["expected_ids"])}。模型报告 {fmt(r["reported_ids"])}。',
                   f'- 全图估算 {r["tokens_full"]:,} 个输入 token。定位和回答实际分别使用 {r["tokens_step1"]:,} 和 {r["tokens_step2"]:,} 个。', ""])
        if r["error"]:
            md.extend([r["error"],""])
    (run/"结果报告.md").write_text("\n".join(md+[caveat,""]), encoding="utf-8")
