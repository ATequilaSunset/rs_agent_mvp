"""Separate review of q0138 after the worker-device fix; preserves run_001."""
from datetime import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]
RUN = BASE/'run_002'
REVIEW = BASE/'retest_review'


def read(path):
    return json.loads(Path(path).read_text())


def main():
    spec = importlib.util.spec_from_file_location('exp8_review',BASE/'analyze.py')
    module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    REVIEW.mkdir(exist_ok=True);(REVIEW/'figures').mkdir(exist_ok=True)
    module.BASE,module.RUN = REVIEW,RUN
    validation = module.validate_upstream_run(RUN)
    assert validation['passed'],validation
    report = read(RUN/'report.json')
    assert len(report['cases'])==1
    case = report['cases'][0]
    sid = case['sample_id'];folder = RUN/'samples'/sid
    extraction = read(folder/'upstream'/('extraction_results.json' if case['status']=='completed' else 'extraction_results.partial.json'))
    previous = read(BASE/'run_001/samples'/sid/'upstream/extraction_results.partial.json')
    assert previous['image']==extraction['image']
    before = read(BASE/'source_before.json')
    changed = [name for name,h in before.items() if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=h]
    assert changed==['src/rs_agent/sam3_worker.py'],changed
    declarations = {r['category']:set(r['attributes']) for r in case['requirements']}
    evidence_missing = [{'object_id':o['id'],'attribute':a} for o in extraction['objects'] if o['category']=='vehicle'
                        for a in ('bbox','mask','area_px2') if o['attribute_status'].get(a)!='available']
    task_evidence_passed = (case['status']=='completed' and {'bbox','mask','area_px2'}<=declarations.get('vehicle',set())
                            and any(o['category']=='vehicle' for o in extraction['objects']) and not evidence_missing)
    baseline_hbb = read(BASE/'run_001/samples'/sid/'upstream/round_01/observation.json')
    retest_hbb = read(folder/'upstream/round_01/observation.json')
    hbb_same = baseline_hbb['detections']==retest_hbb['detections']
    runtimes = [read(p) for p in (folder/'upstream').glob('round_*/tool/worker_runtime.json') if 'sam3_source' in read(p)]
    assert all(r['device']=='cuda:1' and r['cuda_current_device']==1 for r in runtimes)
    module.visualize(sid,extraction,case['status'])
    graph_path=folder/'transition/graph.json'
    graph=read(graph_path) if graph_path.exists() else None
    audit={'created_at':datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),'run':'run_002','baseline_run':'run_001',
           'case':case,'validation':validation,'task_evidence_passed':task_evidence_passed,
           'expected_evidence_missing':evidence_missing,'baseline_hbb_detections_identical':hbb_same,
           'source_changed_only':changed,'worker_cuda_binding_verified':bool(runtimes),
           'worker_devices':[{'device':r['device'],'cuda_current_device':r['cuda_current_device'],
                              'cuda_visible_devices':r['cuda_visible_devices']} for r in runtimes],
           'graph_entities':len(graph['E']) if graph else None,'graph_relations':len(graph['V']) if graph else None,
           'objects':extraction['objects'],'downstream_model_calls':0}
    module.write(REVIEW/'summary.json',audit)
    first=read(BASE/'summary.json')
    latest=[{'sample_id':c['sample_id'],'source_run':'run_002' if c['sample_id']==sid else 'run_001',
             'status':case['status'] if c['sample_id']==sid else c['status'],
             'task_evidence_passed':task_evidence_passed if c['sample_id']==sid else c['task_evidence_passed']}
            for c in first['cases']]
    module.write(BASE/'final_summary.json',{'scope':'Three selected upstream tests; initial results and separate runtime-fix retest',
        'baseline_completed':first['completed'],'baseline_cases':3,'retest_sample_id':sid,'retest_status':case['status'],
        'latest_cases':latest,'same_model_prompt_thresholds_and_public_inputs':True,
        'runtime_source_change':'src/rs_agent/sam3_worker.py only; current CUDA binding before model construction',
        'downstream_changed':False,'downstream_model_calls':0,'baseline_summary':'summary.json','retest_summary':'retest_review/summary.json'})
    print(json.dumps({k:v for k,v in audit.items() if k!='objects'},ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
