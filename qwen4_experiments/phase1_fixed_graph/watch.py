"""Publish a label-free progress page, then score once all tasks are terminal."""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import time
from run import OUT, HERE, load, sha256
from dashboard import one, render, RULES
from report import package


def snapshot(out,meta):
    site=out/"review"
    site.mkdir(parents=True,exist_ok=True)
    rows=[]
    for q in meta["samples"]:
        sid=q["sample_id"]
        path=out/"samples"/sid/"terminal.json"
        pending=not path.exists()
        result=load(path) if not pending else dict(sample_id=sid,route="—",status="preview",actual_completion_attempts=[])
        row=one(out,site,q,result,{},preview=True)
        row.update(grade="等待推理" if pending else "尚未评分",tier="pending",style="")
        if pending:row.update(prediction="等待本题推理完成",reason="")
        rows.append(row)
    n=sum(r["status"]!="preview" for r in rows)
    stats=[["推理进度",f"{n} / {len(rows)}","仅查看公开问题、图与预测"],
           ["通过答案校验",sum(r["status"]=="answered" for r in rows),"仅表示有有效输出"],
           ["当前评分","待完成","统一在推理结束后比对标注"]]
    render(site,dict(uid=sha256(out/"manifest.json"),running=True,rows=rows,stats=stats,rules=RULES))
    return n


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--run",default=OUT.name)
    ap.add_argument("--once",action="store_true")
    args=ap.parse_args()
    out=(HERE/args.run).resolve()
    if out.parent!=HERE or not out.name.startswith("run_"):ap.error("Expected run_*")
    meta=load(out/"manifest.json")
    seen=-1
    while True:
        files=list((out/"samples").glob("*/terminal.json"))
        if len(files)==len(meta["samples"]):
            package(out)
            return
        if len(files)!=seen:
            seen=snapshot(out,meta)
            print(datetime.now(timezone.utc).isoformat(),"Preview",seen,flush=True)
        if args.once:return
        time.sleep(25)


if __name__=="__main__":
    main()
