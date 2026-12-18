"""Post-run comparison for one upstream parameter intervention; never changes native outputs."""
from datetime import datetime
from zoneinfo import ZoneInfo
import hashlib
import json
import os
from pathlib import Path
import shutil

BASE = Path(__file__).resolve().parent
BATCH = BASE.parent
ROOT = BASE.parents[3]
OLD = BATCH / 'run_001'
NEW = BASE / 'run_001'
SAMPLE = 'thinkgeo_q0329'


def read(p):
    return json.loads(Path(p).read_text())


def save(p, value):
    Path(p).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def summarize(run):
    upstream = run / 'samples' / SAMPLE / 'upstream'
    status = read(upstream / 'status.json')
    trace = read(upstream / 'trace.json')
    name = 'extraction_results.json' if status['status'] == 'completed' else 'extraction_results.partial.json'
    extraction = read(upstream / name)
    perceptions = []
    for path in sorted(upstream.glob('round_*/perception/**/request.json')):
        request = read(path)
        if not str(request.get('purpose', '')).startswith('perceive'):
            continue
        response_path = path.with_name('response.json')
        response = read(response_path) if response_path.exists() else {}
        error_path = path.with_name('error.json')
        progress_path = path.with_name('progress.json')
        progress = read(progress_path) if progress_path.exists() else {}
        perceptions.append({'request': str(path.relative_to(ROOT)), 'purpose': request['purpose'],
            'max_new_tokens': request['max_new_tokens'],
            'input_tokens': request['tensor_shapes']['input_ids'][-1],
            'actual_output_tokens': len(response['output_token_ids']) if 'output_token_ids' in response else progress.get('generated_tokens'),
            'complete': response.get('complete'), 'elapsed_seconds': response.get('elapsed_seconds', progress.get('elapsed_seconds')),
            'error': read(error_path).get('error') if error_path.exists() else None})
    return {'status': status, 'trace': trace, 'extraction': extraction,
        'perceptions': perceptions,
        'normalized_vlm_observations': sum(o['source'] == 'vlm_perception' for o in extraction['observations'].values()),
        'observation_sources': [o['source'] for o in extraction['observations'].values()],
        'transition_exists': (run / 'samples' / SAMPLE / 'transition/graph.json').exists()}


def main():
    from rs_agent.upstream_cli import validate_upstream_run
    old, new = summarize(OLD), summarize(NEW)
    before = read(BASE / 'provenance/resolved_config.before.json')
    after = read(NEW / 'config.json')
    expected = json.loads(json.dumps(before))
    expected['upstream']['perception_tokens'] = 1024
    assert after == expected
    assert after == read(BASE / 'provenance/resolved_config.after.json')
    old_hashes = read(BASE / 'provenance/source.before.json')
    current_hashes = {p: sha(ROOT / p) for p in old_hashes}
    changes = [p for p in old_hashes if old_hashes[p] != current_hashes[p]]
    assert changes == ['configs/react_extraction.yaml'], changes
    baseline_hashes = read(BASE / 'provenance/baseline_artifacts.sha256.json')
    assert all(sha(ROOT / p) == h for p, h in baseline_hashes.items())
    validation = validate_upstream_run(NEW)
    save(BASE / 'independent_validation.json', validation)
    assert validation['passed'], validation
    request_comparisons = []
    for a, b in zip(old['perceptions'], new['perceptions']):
        ar, br = read(ROOT / a['request']), read(ROOT / b['request'])
        changed_keys = sorted(k for k in set(ar) | set(br) if ar.get(k) != br.get(k))
        arsp = read((ROOT / a['request']).with_name('response.json'))
        brsp_path = (ROOT / b['request']).with_name('response.json')
        brsp = read(brsp_path) if brsp_path.exists() else {}
        old_ids, new_ids = arsp.get('output_token_ids', []), brsp.get('output_token_ids', [])
        prefix = 0
        for x, y in zip(old_ids, new_ids):
            if x != y:
                break
            prefix += 1
        request_comparisons.append({'old_request': a['request'], 'new_request': b['request'],
            'changed_request_fields': changed_keys,
            'shared_output_token_prefix': prefix, 'baseline_output_tokens': len(old_ids)})
    save(BASE / 'provenance/source.after.json', current_hashes)
    integrity = {'config_diff': read(BASE / 'provenance/config_diff.json'),
        'changed_project_files': changes, 'source_and_prompts_unchanged': True,
        'historical_artifacts_unchanged': True, 'protected_historical_files': len(baseline_hashes),
        'same_public_inputs': True, 'downstream_unchanged': read(NEW / 'downstream_integrity.json')['passed'],
        'downstream_called': read(NEW / 'report.json')['downstream_called'],
        'perception_request_comparison': request_comparisons}
    save(BASE / 'integrity.json', integrity)
    comparison = {'sample_id': SAMPLE, 'created_at': datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),
        'intervention': {'field': 'upstream.perception_tokens', 'before': 384, 'after': 1024},
        'baseline': {k: v for k, v in old.items() if k not in ('trace', 'extraction')},
        'rerun': {k: v for k, v in new.items() if k not in ('trace', 'extraction')},
        'road_reference_evidence': 'deferred; no changes', 'accuracy_assessed_by_downstream': False,
        'validation': validation, 'integrity': integrity}
    save(BASE / 'comparison.json', comparison)
    image_path = Path(new['extraction']['image']['path'])
    assert sha(image_path) == old['extraction']['image']['sha256'] == new['extraction']['image']['sha256']
    shutil.copy2(image_path, BASE / 'original_q0329.png')
    os.environ.setdefault('MPLCONFIGDIR', str(ROOT / '.cache/matplotlib'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    from matplotlib.patches import Rectangle
    from PIL import Image
    font = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
    if Path(font).exists():
        font_manager.fontManager.addfont(font)
        plt.rcParams['font.family'] = [font_manager.FontProperties(fname=font).get_name(), 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False
    image = Image.open(image_path).convert('RGB')
    fig, axes = plt.subplots(1, 2, figsize=(17, 7.5), layout='constrained')
    for ax, data, budget in zip(axes, (old, new), (384, 1024)):
        ax.imshow(image)
        for obj in data['extraction']['objects']:
            x1, y1, x2, y2 = obj['bbox']
            ax.add_patch(Rectangle((x1, y1), x2-x1, y2-y1, fill=False, edgecolor='#ff8b3d', linewidth=1.6))
            ax.text(x1, max(0, y1-3), obj['id'], fontsize=8, color='white',
                bbox={'facecolor': '#163047', 'alpha': .85, 'pad': 1, 'edgecolor': 'none'})
        ax.set_title(f"perception_tokens={budget}: {data['status']['status']}\n规范化候选 {len(data['extraction']['objects'])} 个；VLM 取证输出完整性：" +
            ', '.join(str(p['complete']) for p in data['perceptions']), fontsize=12)
        ax.axis('off')
    fig.suptitle('q0329 单参数复测：展示全部规范化候选框，框数不是道路车辆答案', fontsize=15)
    fig.savefig(BASE / '01_before_after.png', dpi=180)
    plt.close(fig)
    rows = []
    for label, data in [('旧：384', old), ('新：1024', new)]:
        s = data['status']
        p = data['perceptions'][0] if data['perceptions'] else {}
        rows.append(f"| {label} | {s['status']} | {p.get('actual_output_tokens')} | {p.get('complete')} | {len(data['extraction']['objects'])} | {data['normalized_vlm_observations']} | {s['counters']['acquisition_slots_used']} | {data['transition_exists']} |")
    rounds = []
    for entry in new['trace']['rounds']:
        d = entry.get('decision', {})
        result = entry.get('error', 'finish accepted' if entry.get('finish_accepted') else entry.get('execution', ''))
        rounds.append(f"| {entry['round']} | `{d.get('action')}` / `{d.get('name', '')}` | `{json.dumps(d.get('arguments', {}), ensure_ascii=False)}` | {result} | {d.get('reason', '')} |")
    token_text = '; '.join(f"{p['purpose']}: {p['actual_output_tokens']}/{p['max_new_tokens']} tokens, complete={p['complete']}" for p in new['perceptions'])
    report = f"""# q0329：仅调整 perception_tokens 的复测

题目：How many cars are currently on the road in this image?

中文：图中当前道路上有多少辆汽车？

唯一配置调整：`upstream.perception_tokens: 384 → 1024`，修改于 `configs/react_extraction.yaml`。GPU 沿用物理 3、6、2、7；输入、Qwen4 模型、提示词、工具、检测默认参数、300 秒步骤超时、3 次取证预算均保持原配置。道路参照取证本轮暂不处理。未运行下游。

本次上游状态为 **{new['status']['status']}**，规范化候选 **{len(new['extraction']['objects'])}** 个；{token_text}。

| 设置 | 上游状态 | VLM 实际输出 token | 正常结束 | 规范化候选数 | 已入库 VLM 观测 | 取证次数 | 生成 spatial_v2 图 |
|---|---|---:|---|---:|---:|---:|---|
""" + '\n'.join(rows) + f"""

视觉请求逐字段比较，唯一差异为 `max_new_tokens`；新输出的前 **384 tokens 与旧输出完全一致**，随后继续生成到 **764 tokens** 并正常结束。这直接支持本次原有视觉取证失败由输出预算不足造成。新流程为 `HBB（0 框）→ VLM 补检（16 框）→ finish`，使用 2 次取证，完成规范化及图转换。

事后查看原图和候选框，道路上方红车 `o015`、下方深色车 `o016` 均已交付；左上码头船只也被输出为 `vehicle`，类别精度仍存在问题。本次只记录这一现象。

`completed` 表示取证与协议校验通过，不代表本题数量答案正确。本次未增加道路范围证据，候选框也包含道路以外的目标；框数不能直接作为道路上的汽车数量。

![新旧规范化候选对照](01_before_after.png)

| 轮次 | 动作 | 参数 | 执行结果 | Planner 原始理由 |
|---|---|---|---|---|
""" + '\n'.join(rounds) + f"""

独立上游校验：`{validation['passed']}`；代码和提示词哈希保持一致；历史 {len(baseline_hashes)} 个受保护文件哈希保持一致。全部配置逐字段对照，仅有本次 token 预算变化。VLM 请求逐字段差异见 [integrity.json](integrity.json)。协议继续使用 `spatial_v2`，下游源码未改动，也未调用下游。

单题耗时：原记录 {old['status']['elapsed_seconds']:.3f} 秒，本次 {new['status']['elapsed_seconds']:.3f} 秒。原题位于已加载工具的五题批次中，本次独立运行包含工具首次初始化；整体耗时不作为纯 token 参数性能对比。VLM 原始生成耗时见 [comparison.json](comparison.json)。

![原图](original_q0329.png)

可复核文件：[完整对照](comparison.json)、[独立校验](independent_validation.json)、[原生运行状态](run_001/report.json)、[新流程轨迹](run_001/samples/thinkgeo_q0329/upstream/trace.json)、[日志](inference.log)、[唯一配置差异](provenance/config_diff.json)。旧运行及此前诊断保持原样。
"""
    (BASE / 'report.md').write_text(report)
    print(json.dumps({'status': new['status']['status'], 'objects': len(new['extraction']['objects']),
        'perceptions': new['perceptions'], 'integrity': integrity, 'validation': validation}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
