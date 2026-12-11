"""Re-score saved terminal outcomes with Exp9 abstention statuses recognized.
No inference, no rewriting original experiment artifacts or source code.
"""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]; sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'src'))
from wrj_scripts.run_exp8_unified import load_frozen_dataset
from wrj_scripts.exp8_runtime import sha256
from wrj_scripts import exp8_benchmark_scoring as scoring
from wrj_scripts.run_exp9_spatial import CONDITIONS
HERE=Path(__file__).resolve().parent; RUN=HERE.parent/'smoke4_20261208_001'
config=json.loads((RUN/'config.json').read_text()); experiment=config['experiment']; summary=json.loads((RUN/'summary.json').read_text())
assert summary['error']=='ValueError: Refuse scoring nonterminal sample dior-center-12011'
for p,h in config['code_hashes'].items():assert sha256(ROOT/p)==h,p
queries,graphs,source=load_frozen_dataset('fixed_20261208_001'); queries=queries[:4]
results={c:[json.loads(x) for x in (RUN/c/'outcomes.jsonl').read_text().splitlines() if x.strip()] for c in CONDITIONS}
new_terminal={'landmark_insufficient_evidence','landmark_ambiguous'}
observed={r['status'] for rs in results.values() for r in rs}
assert observed-scoring.TERMINAL==new_terminal
for c,rs in results.items():
    assert len(rs)==4
    for q,r in zip(queries,rs):
        assert r==json.loads((RUN/c/'samples'/q['sample_id']/'result.json').read_text())
        assert all(a['status']=='completed' for a in r['actual_completion_attempts'])
        if r['status'] in new_terminal:assert r['answer'] is None and r['locator_validation']['status'] in {'insufficient_evidence','ambiguous'}
scoring.TERMINAL=scoring.TERMINAL|new_terminal
result=scoring.score_benchmark_after_all(queries,graphs,results,experiment)
result['rescore_audit']={'reason':summary['error'],'recognized_additional_exp9_terminal_statuses':sorted(new_terminal),'new_model_calls':0,'original_artifacts_unchanged':True,'original_code_hashes_match':True,'original_scoring_rules_unchanged':True}
with (RUN/'recovered_benchmark_evaluation.json').open('x') as f:json.dump(result,f,ensure_ascii=False,indent=2);f.write('\n')
for c,g in result['groups'].items():
    print(c,{k:v for k,v in g.items() if k not in {'rows','by_source'}})
    for r in g['rows']:print(r['sample_id'],r.get('inference_status'),r.get('correct'),r.get('score_status'),r.get('reason'))
