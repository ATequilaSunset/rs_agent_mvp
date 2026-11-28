"""Render a saved stage-3 run. This command never calls a model or changes IDs."""
import argparse
import base64
import html
import json
from pathlib import Path


def render(run_dir, image_path=None):
    folder = Path(run_dir).resolve()
    prepared = json.loads((folder / "prepare.json").read_text(encoding="utf-8"))
    answer = json.loads((folder / "answer.json").read_text(encoding="utf-8"))
    graph = prepared.get("TEXT_star")
    figure = None
    if graph:
        nodes = graph["E"]
        width = max(n["bbox"][2] for n in nodes) * 1.06
        height = max(n["bbox"][3] for n in nodes) * 1.06
        background = ""
        if image_path:
            from PIL import Image
            path = Path(image_path).resolve()
            with Image.open(path) as picture:
                width, height = picture.size
                kind = "image/png" if picture.format == "PNG" else "image/jpeg"
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
            background = f'<image width="{width}" height="{height}" href="data:{kind};base64,{encoded}"/>'
        ref_ids = set(prepared["bindings"]["reference_ids"])
        candidates = set(prepared["bindings"]["candidate_ids"])
        selected = set(answer.get("target_ids") or [])
        font_size = max(width, height) / 65
        parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img">',
                 '<rect width="100%" height="100%" fill="#f8fafc"/>', background]
        for n in nodes:
            if n["id"] not in ref_ids:
                continue
            cx, cy = n["center"]
            parts.append(f'<path d="M {cx} 0 V {height} M 0 {cy} H {width}" stroke="#eab308" stroke-dasharray="4 4" opacity=".7"/>')
        by_id = {n["id"]: n for n in nodes}
        for cid in candidates:
            for rid in ref_ids:
                a, b = by_id[cid]["center"], by_id[rid]["center"]
                parts.append(f'<path d="M {a[0]} {a[1]} L {b[0]} {b[1]}" stroke="#3b82f6" stroke-dasharray="2 4" opacity=".35"/>')
        # Paint selected/reference boxes last so the input evidence remains visible.
        ordered = sorted(nodes, key=lambda n: (n["id"] in candidates, n["id"] in selected, n["id"] in ref_ids))
        for n in ordered:
            nid = n["id"]
            color = "#eab308" if nid in ref_ids else "#16a34a" if nid in selected else "#2563eb" if nid in candidates else "#64748b"
            x1, y1, x2, y2 = n["bbox"]
            cx, cy = n["center"]
            label = html.escape(nid + " " + n["category"])
            line_width = max(width, height) / (330 if nid in selected or nid in ref_ids else 650)
            parts.append(f'<rect x="{x1}" y="{y1}" width="{x2-x1}" height="{y2-y1}" stroke="{color}" stroke-width="{line_width}" fill="none"/>')
            parts.append(f'<circle cx="{cx}" cy="{cy}" r="{line_width}" fill="{color}"/>')
            label_y = max(font_size, y1 - font_size / 4)
            parts.append(f'<text x="{x1}" y="{label_y}" fill="{color}" font-family="sans-serif" font-size="{font_size}" stroke="white" stroke-width="{font_size/12}" paint-order="stroke">{label}</text>')
        parts.append("</svg>")
        figure = "TEXT_star.svg"
        (folder / figure).write_text("".join(parts), encoding="utf-8")
    links = []
    for name in ("raw_input.json", "TEXT_star.json", "bindings.json", "projection_audit.json", "prepare.json",
                 "request.json", "response.json", "llm_thinking.txt", "llm_final_answer.txt", "generation.json",
                 "answer.json", "feedback.json", "trace.json"):
        if (folder / name).is_file():
            links.append(f'<a href="{name}">{name}</a>')
    mode = answer.get("execution_mode", "unknown")
    title = html.escape(str(answer.get("query", prepared.get("query", ""))))
    status = html.escape(str(answer["status"]))
    details = html.escape(json.dumps({k: answer.get(k) for k in ("execution_mode", "model_call_count", "target_ids", "raw_target_ids", "evidence_consistency", "feedback")}, ensure_ascii=False, indent=2))
    preview = f'<img src="{figure}" alt="当前TEXT全部对象、参照与有效选择">' if figure else '<p>输入准备未完成，无有效TEXT*。</p>'
    page = f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>下游执行记录</title><style>body{{font-family:system-ui,sans-serif;max-width:1200px;margin:25px auto;padding:12px;color:#17212b}}img{{width:100%;max-height:850px;object-fit:contain;border:1px solid #cbd5e1}}a{{display:inline-block;margin:6px;color:#1d4ed8}}pre{{white-space:pre-wrap;background:#f1f5f9;padding:14px}}</style>
<h1>{title}</h1><p>模式：{html.escape(mode)}；状态：{status}。黄色=参照，蓝色=全部类别候选，绿色=通过校验的有效选择，灰色=其他对象。</p>
<p>虚线连接全部候选到参照，不代表已满足方位；坐标轴通过参照中心。replay仅为保存响应的离线回放。图内校验通过不证明检测完备。</p>
{preview}<p>{' · '.join(links)}</p><pre>{details}</pre></html>'''
    path = folder / "review.html"
    path.write_text(page, encoding="utf-8")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--image", type=Path)
    args = parser.parse_args()
    print(render(args.run_dir, args.image))


if __name__ == "__main__":
    main()
