"""Export offline review, per-sample spreadsheet, score report and portable bundle."""
from collections import defaultdict, Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
import argparse
import csv
import json
import shutil
from statistics import median
from zipfile import ZipFile, ZIP_DEFLATED

from openpyxl import Workbook,load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from run import ROOT, HERE, OUT, load, save, sha256
from dashboard import build, SOURCES, RULES, pct, ROUTES, STATUS

FIELDS=[
 ("sid","题号",25),("source","数据",14),("kind","题型",19),("question","原问题",48),("zh","中文辅助",42),
 ("grade","比对结果",15),("statusCN","系统状态",17),("prediction","系统最终输出",34),
 ("refTitle","标注性质",22),("refText","参考答案",42),("manual","人工判定",16),("cause","归因",24),
 ("comment","审核备注",42),("reason","模型说明",52),("advice","复核提示",45),
 ("rejected","未通过校验的候选",34),("rawMatch","候选集合匹配正式标注",19),
 ("coverage","图中可匹配全部标注",19),("routeCN","实际路径",16),("landmarks","参照物",23),
 ("calls","调用次数",13),("prompt","输入 tokens",16),("completion","输出 tokens",16),
 ("elapsed","题目用时（秒）",17),("originalEdges","原始边数",13),("selectedEdges","投影后边数",15),
 ("image_id","图像 ID",15),("photo","原图路径",32),("card","题卡路径",32),
 ("final","原始最终答复",58),("reversedEdges","原始反向引用数",17),("initialNote","ThinkGeo 语义初核说明",60),
 ("grounded","重新取证边数",15),("baselineCorrect","原流程同题正确",16),("imageNote","原图复核意见",50)
]


def excluded():
    """Separate upstream failures. Never include these as downstream tasks."""
    seen={}
    done=set()
    for p in sorted((ROOT/"lz_results/exp_thinkgeo").rglob("graph.jsonl")):
        for r in load(p.parent/"report.json")["cases"]:
            sid=r["sample_id"]
            if r["status"]=="completed":done.add(sid)
            else:seen.setdefault(sid,[]).append((p,r))
    result=[]
    for sid in sorted(set(seen)-done):
        p,r=seen[sid][-1]
        req=load(p.parent/"samples"/sid/"upstream/request.json")
        result.append([sid,req["question"],r["failure"],str((p.parent/"report.json").relative_to(ROOT))])
    return result


def metric(rows):
    base=[r for r in rows if r["correct"] is not None]
    c=sum(r["correct"] is True for r in base)
    return {"total":len(rows),"eligible":len(base),"correct":c,"scored_wrong":len(base)-c,
            "rate":c/len(base) if base else None, "unscored":len(rows)-len(base),
            "answered":sum(r["status"]=="answered" for r in rows),
            "status":dict(Counter(r["status"] for r in rows)),
            "skipped_context":sum(r["status"] in ("context_error","context_overflow") for r in rows),
            "length_limited":sum(any(a.get("finish_reason")=="length" for a in r["runInfo"]["calls"]) for r in rows),
            "answer_type_mismatch":sum(r["mismatch"] for r in rows),
            "calls":sum(r["calls"] for r in rows),"input_tokens":sum(r["prompt"] for r in rows),
            "output_tokens":sum(r["completion"] for r in rows),
            "seconds":round(sum(r["elapsed"] for r in rows),2)}


def group(rows,keys):
    groups=defaultdict(list)
    for row in rows:groups[" / ".join(str(row[k]) for k in keys)].append(row)
    return {k:metric(v) for k,v in groups.items()}


def summarize(data,missing):
    rows=data["rows"]
    center=[r for r in rows if r["tier"]=="gold"]
    reachable=[r for r in center if r["coverage"]]
    errors=Counter()
    for r in center:
        if r["correct"]:continue
        if not r["coverage"]:label="固定图缺少可匹配的标注对象"
        elif r["rawMatch"]:label="原始集合匹配但未通过校验"
        elif any(a.get("finish_reason")=="length" for a in r["runInfo"]["calls"]):label="生成达到输出上限"
        elif r["status"]=="answered":label="已作答但目标集合不符"
        elif r["status"] in ("context_error","context_overflow"):label="上下文超限"
        elif r["status"].startswith("deferred_") or "landmark" in r["status"]:label="地标定位未完成"
        elif r["status"] in ("needs_evidence","excluded_ambiguous_axis"):label="证据不足或长轴不明确"
        else:label="其他校验或格式失败"
        errors[label]+=1
    replay=data.get("execution")=="replay_run_001"
    times=[r["elapsed"] for r in rows if r["calls"]]
    return dict(uid=data["uid"],execution=data.get("execution"),subset=data.get("subset"),
                new_model_calls=0 if replay else sum(r["calls"] for r in rows),
                baseline_correct=sum(r.get("baselineCorrect") is True for r in rows) if replay else None,
                grounded_cases=sum(bool(r.get("grounded")) for r in rows),
                by_source=group(rows,["source"]),by_task=group(rows,["source","kind"]),
                thinkgeo_preliminary={"matched":sum(r.get("initialMatch") is True for r in rows),
                                      "checked":sum("initialMatch" in r for r in rows)},
                by_route=group(rows,["source","routeCN"]),unscored=sum(r["correct"] is None for r in rows),
                center50_diagnostics={"reachable":metric(reachable), "not_reachable":len(center)-len(reachable),
                "raw_matches":sum(r["rawMatch"] is True for r in center),
                "raw_matches_rejected":sum(r["rawMatch"] is True and not r["correct"] for r in center),
                "reversed_cases":sum(r["reversedEdges"]>0 for r in center),
                "reversed_raw_matches":sum(r["reversedEdges"]>0 and r["rawMatch"] is True for r in center),
                "error_categories":dict(errors)},
                inference={k:v for k,v in metric(rows).items() if k not in ("eligible","correct","scored_wrong","rate")},
                median_seconds=round(median(times),2) if times else None,
                excluded_upstream=[r[0] for r in missing],rules=data["rules"])


def tabular(stats):
    out=[]
    for title,m in stats.items():
        out.append([title,m["total"],m["answered"],m["eligible"],m["correct"] if m["eligible"] else "—",
                    pct(m["correct"],m["eligible"]),m["unscored"],m["skipped_context"],m["length_limited"]])
    return out


HEAD=["样本组","总题数","通过校验作答","有参考可比","匹配","匹配率","待人工","输入超限","输出截断"]


def markdown_table(stats):
    return ["| "+" | ".join(map(str,row))+" |" for row in [HEAD,["---"]+["---:"]*(len(HEAD)-1),*tabular(stats)]]


def subset_markdown(data,s):
    replay=data["execution"]=="replay_run_001"
    n=len(data["rows"])
    lines=["# Qwen4 固定图小样本回归", "",
           "[逐题审核](index.html) · [Excel](审核表.xlsx) · [CSV](逐题结果.csv)", "",
           f"本次只检查选定的 {n} 道题，结果不能外推到完整数据集。"]
    if replay:
        lines.extend(["", "逐次核对原始请求并回放 run_001 的响应，未调用模型。输入图、模型原始输出和评分规则保持不变。"])
        if all(r["tier"]=="gold" for r in data["rows"]):
            before=s["baseline_correct"]
            after=s["by_source"]["center50"]["correct"]
            lines.extend(["",f"按正式标注比对，原流程 **{before}/{n}（{pct(before,n)}）**，本次 **{after}/{n}（{pct(after,n)}）**。"])
    lines.extend(["",f"{s['grounded_cases']} 题从可见图重新提取方向证据。通过图内校验共 {s['inference']['answered']} 题，仍需核对标注。", "",
                  *markdown_table(s["by_source"]), "", "## 逐题结果", "",
                  "| 样本 | 原流程 | 本次 | 系统状态 | 重新取证边数 | 问题 |",
                  "| --- | --- | --- | --- | ---: | --- |"])
    verdict={None:"—",True:"匹配",False:"未匹配"}
    for r in data["rows"]:
        q=r["question"].replace("|","\\|").replace("\n"," ")
        lines.append(f"| [{r['sid']}](index.html#{r['sid']}) | {verdict[r['baselineCorrect']]} | {r['grade']} | {r['statusCN']} | {r['grounded']} | {q} |")
    notes=[f"- [{r['sid']}](index.html#{r['sid']})　{r['imageNote']}" for r in data["rows"] if r.get("imageNote")]
    if notes:
        lines.extend(["","## 原图复核意见","","以下意见仅供排查，不参与推理和评分。","",*notes])
    return "\n".join(lines+[""])


def markdown(data,s):
    if data.get("subset"):
        return subset_markdown(data,s)
    g=s["by_source"]["center50"]
    p=s["by_source"]["pilot27"]
    t=s["by_source"]["thinkgeo"]
    c=s["center50_diagnostics"]
    diag=c["reachable"]
    allr=s["inference"]
    wrong=[r for r in data["rows"] if r["tier"]=="gold" and not r["correct"]]
    review=[r for r in data["rows"] if r["tier"]=="manual"]
    count=lambda m:f"{m['correct']}/{m['eligible']}（{pct(m['correct'],m['eligible'])}）"
    lines=["# 第一阶段 · Qwen4 固定图问答", "",
           "[打开逐题审核页](index.html)　[下载 Excel 审核表](审核表.xlsx)　[查看 CSV](逐题结果.csv)","",
           f"**Center50 正式标注准确率为 {count(g)}。** 在 {g['total']} 道题中，系统有 {g['answered']} 道通过答案校验。主指标保留未作答、超限和校验失败的题目。","",
           f"Pilot27 有 {p['eligible']} 道同版本计算草稿可供比对，草稿一致率为 {count(p)}，还有 {p['unscored']} 道未自动评分。ThinkGeo 的 {t['total']} 道开放式和多类型问题单列复核。共 {s['unscored']} 道题没有自动得分。三个数据集的标注性质不同，不合并为总体准确率。","",
           "## 分组结果","",*markdown_table(s["by_source"]),"",
           "## Center50 错因排查","",
           f"按正式评分所用类别和 IoU 规则，{diag['total']} 道题在固定图中能找到覆盖全部标注目标的一组节点，其中答对 {diag['correct']} 道。另有 {c['not_reachable']} 道题无法仅用图内对象满足这个匹配要求。节点可匹配不保证图上已有正确的参照物和全部测量。","",
           f"另查正常结束、结构合法的原始对象列表，有 {c['raw_matches']} 道与正式标注匹配，其中 {c['raw_matches_rejected']} 道没有通过系统校验。这些题未计入主指标的正确数。","",
           f"对被校验器判为缺少关系的输出逐条复核，{c['reversed_cases']} 道题的方向引用与模型可见图正好相反，其中 {c['reversed_raw_matches']} 道的原始对象集合可匹配标注。此项仅检查左右和上下方向，未替换或交换模型给出的对象。","",
           "下表按优先顺序给每道错题分配一个首要排查方向，先查图中能否覆盖标注，再查原始候选和输出状态。归类只提供排查线索。","",
           "| 排查方向 | 题数 |","| --- | ---: |",*[f"| {k} | {v} |" for k,v in c["error_categories"].items()],"",
           "## 分题型","",*markdown_table(s["by_task"]),"",
           "## 按实际推理路径","",*markdown_table(s["by_route"]),"",
           "不同路径对应不同题目和图规模，不能据此判断哪种策略在相同输入下更好。","",
           "## 运行与复核","",
           f"共 {allr['total']} 题，{allr['calls']} 次模型生成，{allr['input_tokens']:,} 个输入 tokens，{allr['output_tokens']:,} 个输出 tokens。{allr['answered']} 题通过答案校验，{allr['skipped_context']} 题在输入预算检查时停止，{allr['length_limited']} 题达到输出上限后截断。实际调用模型的单题耗时中位数为 {s['median_seconds']} 秒。","",
           "六卡 BF16 共享一个 Qwen4-35B-A3B 实例，启用思考。上下文为 40,960 tokens，地标请求预留 1,024，答案请求预留 4,096。DIOR 直接复用自适应地标分流，ThinkGeo 使用全图工作流。本次固定已有预测图，没有重跑上游。","",
           *["- "+r for r in data["rules"]],"",
           f"有 {len(s['excluded_upstream'])} 道其他 ThinkGeo 题在上游未产出完整图，详见[上游未成图清单](上游未成图.csv)。这些题不在本次下游分母内。","",
           "## 审核快捷入口",""]
    check=s["thinkgeo_preliminary"]
    if check["checked"]:
        lines.extend(["### ThinkGeo 逐题初核","",
           f"将已通过系统校验的答复和公开说明与原题评分条件逐一核对，初步相符 {check['matched']}/{check['checked']}（{pct(check['matched'],check['checked'])}）。这是助手的事后语义初核，尚待人工确认，不并入正式准确率。","",
           "| 题号 | 初核 | 核对依据 |","| --- | --- | --- |"])
        lines.extend(f"| [{r['sid']}](index.html#{r['sid']}) | {r['grade']} | {r['initialNote']} |"
                     for r in data["rows"] if "initialMatch" in r)
        lines.append("")
    for title,rs in [("Center50 错题",wrong),("待人工核对",review)]:
        lines.extend(["### "+title,"","　".join(f"[{r['sid']}](index.html#{r['sid']})" for r in rs),""])
    return "\n".join(lines)+"\n"


def values(row):
    for key,_,_ in FIELDS:
        v=row.get(key)
        if v is None:yield ""
        elif isinstance(v,bool):yield "是" if v else "否"
        elif isinstance(v,list):yield "、".join(map(str,v))
        elif isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")): yield "'"+v
        else:yield v


def write_csv(path,records):
    with path.open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f)
        writer.writerows(records)


def sheet_format(sheet,widths,details=False):
    sheet.sheet_view.showGridLines=False
    sheet.freeze_panes="B2" if details else "A2"
    sheet.auto_filter.ref=sheet.dimensions
    for i,w in enumerate(widths,1):sheet.column_dimensions[get_column_letter(i)].width=w
    for idx,row in enumerate(sheet,1):
        sheet.row_dimensions[idx].height=32 if idx==1 else 64 if details else 30
        for col,c in enumerate(row,1):
            manual=details and 11<=col<=13 and sheet.title=="逐题审核"
            bg="163A50" if idx==1 else "FFF3D2" if manual else "F1F7F7" if idx%2==0 else "FFFFFF"
            if sheet.title=="逐题审核" and idx!=1 and col==6:
                bg={"正确":"C9ECDD","错误":"FBE2DD","待人工":"FFEAC4","草稿不符":"FFF1CC"}.get(c.value,"EBF4FA")
            c.fill=PatternFill("solid",fgColor=bg)
            c.font=Font(name="Microsoft YaHei",size=10,color="FFFFFF" if idx==1 else "12625E" if c.hyperlink else "213C4C",
                        bold=idx==1,underline="single" if c.hyperlink else None)
            c.alignment=Alignment(vertical="center",wrap_text=True)


def table(site,s,data,missing):
    header=[v[1] for v in FIELDS]
    if data["execution"]=="replay_run_001":
        header[20:24]=["历史请求次数","历史输入 tokens","历史输出 tokens","回放耗时（秒）"]
    records=[header]+[list(values(r)) for r in data["rows"]]
    no_graph=[["题号","问题","未生成图原因","项目内原始记录"]]+missing
    write_csv(site/"逐题结果.csv",records)
    write_csv(site/"上游未成图.csv",no_graph)
    book=Workbook()
    overview=book.active
    overview.title="总体结果"
    for sheet,stat in [(overview,"by_source"),(book.create_sheet("分题型"),"by_task"),(book.create_sheet("按路径"),"by_route")]:
        for row in [HEAD,*tabular(s[stat])]:sheet.append(row)
        sheet_format(sheet,[35,12,17,17,13,14,12,12,12])
    ws=book.create_sheet("逐题审核",1)
    for row in records:ws.append(row)
    for i,r in enumerate(data["rows"],2):
        ws.cell(i,1).hyperlink="index.html#"+r["sid"]
        ws.cell(i,28).hyperlink=r["photo"]
        if r["card"]:ws.cell(i,29).hyperlink=r["card"]
    validation=DataValidation(type="list",formula1='"正确,错误,存疑,无法判定"',allow_blank=True)
    ws.add_data_validation(validation)
    validation.add("K2:K"+str(len(records)))
    sheet_format(ws,[v[2] for v in FIELDS],True)
    other=book.create_sheet("上游未成图")
    for row in no_graph:other.append(row)
    sheet_format(other,[26,55,65,64],True)
    rules=book.create_sheet("评分说明")
    rules.append(["指标解释（黄色列供人工填写，与网页标记分开保存）"])
    for r in data["rules"]:rules.append([r])
    sheet_format(rules,[120],True)
    target=site/"审核表.xlsx"
    book.save(target)
    test=load_workbook(target,read_only=True)
    if test["逐题审核"].max_row!=len(records):raise ValueError("Incomplete workbook")
    test.close()


def package(out=OUT):
    data=build(out)
    site=out/"review"
    missing=[] if data["subset"] else excluded()
    stats=summarize(data,missing)
    save(site/"summary.json",stats)
    (site/"结果报告.md").write_text(markdown(data,stats),encoding="utf8")
    table(site,stats,data,missing)
    for row in data["rows"]:
        for name in [row["photo"],row["card"]]:
            if name and not (site/name).is_file():raise FileNotFoundError(name)
    save(out/"evaluation"/"report_sources.json",{p.name:sha256(p) for p in HERE.iterdir() if p.suffix in (".py",".html",".js")})
    target=out/"Qwen4_phase1_review.zip"
    with ZipFile(target,"w",ZIP_DEFLATED,compresslevel=4) as zf:
        for path in sorted(site.rglob("*")):
            if path.is_file():zf.write(path,"review/"+path.relative_to(site).as_posix())
    with ZipFile(target) as zf:assert zf.testzip() is None
    print("Verified",target,sha256(target))
    return stats


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--run",default=OUT.name)
    name=ap.parse_args().run
    folder=(HERE/name).resolve()
    if folder.parent!=HERE or not folder.name.startswith("run_"):ap.error("Expected run_*")
    package(folder)
