"""Read-only validation by default; report writing is allowed before freeze only."""
import argparse
from collections import Counter
import copy
import difflib
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def load_module(filename, name):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_jsonl(path):
    rows = []
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate key: {key}")
            result[key] = value
        return result
    for number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            raise ValueError(f"Blank JSONL line {number}: {path}")
        rows.append(json.loads(line, object_pairs_hook=unique))
    return rows


def digest(data):
    return hashlib.sha256(data).hexdigest()


def audit_geometry_case(text):
    """Synthetic-only oracle. It is never called by retrieve.py."""
    refs = [n for n in text["E"] if n["category"] == "车"]
    assert len(refs) == 1
    ref = refs[0]
    distances = {}
    eligible = []
    for node in text["E"]:
        if node["category"] != "船":
            continue
        x1,y1,x2,y2 = node["bbox"]
        cx,cy = (x1+x2)/2,(y1+y2)/2
        a,b,c,d = ref["bbox"]
        if cx < a and cy > d:
            distance = math.hypot(max(a-cx,0,cx-c),max(b-cy,0,cy-d))
            distances[node["id"]] = distance
            eligible.append(node["id"])
            supplied = [e[3] for e in text.get("V",[]) if e[:3] == [node["id"],"dist_box_px",ref["id"]]]
            if supplied:
                assert len(supplied) == 1 and abs(supplied[0]-distance) < 1e-6
    return sorted(eligible,key=distances.get)[:2], eligible, distances


def run_selfchecks():
    retrieval = load_module("retrieve.py", "kb_retrieval_for_selfcheck")
    cases = read_jsonl(HERE / "selfcheck_cases.jsonl")
    assert len(cases) == 2
    results = []
    for case in cases:
        original = copy.deepcopy(case["TEXT"])
        hit = retrieval.retrieve(case["query"], case["TEXT"])
        assert case["TEXT"] == original, "Retrieval mutated TEXT"
        assert set(case["required_rule_ids"]) <= set(hit["matched_ids"]), (case['id'], hit['matched_ids'])
        # Rules must still hit without any scene evidence or any scene identifiers.
        without_text = retrieval.retrieve(case["query"], None)
        empty_text = retrieval.retrieve(case["query"], {"E":[],"V":[]})
        assert without_text["matched_ids"] == empty_text["matched_ids"] == hit["matched_ids"]
        result = {"case_id":case["id"],"query":case["query"],"matched_ids":hit["matched_ids"],
            "seed_ids":hit["seed_ids"],"hit_reasons":[{"id":r['id'],"reasons":r['hit_reasons']} for r in hit['rules']],
            "expected_handling":case["expected"],"evidence_independent_retrieval":True,
            "rule_count_after_dependency_expansion":len(hit["matched_ids"]),
            "serialized_rule_characters":hit["serialized_rule_characters"],"llm_invoked":False}
        result["knowledge_context_characters"] = hit["knowledge_context_characters"]
        if case["id"] == "synthetic_complete":
            expected, eligible, distances = audit_geometry_case(case["TEXT"])
            assert expected == case["expected"]["target_ids"]
            assert len(eligible) > len(expected) and set(eligible[:2]) != set(expected)
            permutations = []
            for field in ("E","V"):
                variant = copy.deepcopy(case["TEXT"])
                variant[field].reverse()
                other = "V" if field == "E" else "E"
                assert variant[other] == case["TEXT"][other]
                assert Counter(json.dumps(x,sort_keys=True) for x in variant[field]) == Counter(json.dumps(x,sort_keys=True) for x in case["TEXT"][field])
                variant_expected, _, _ = audit_geometry_case(variant)
                variant_hits = retrieval.retrieve(case["query"],variant)
                assert set(variant_expected) == set(expected)
                assert variant_hits["matched_ids"] == hit["matched_ids"]
                permutations.append({"changed_field":field,"facts_unchanged":True,"expected_target_ids":variant_expected,
                    "retrieval_ids_unchanged":True,"expected_answer_set_unchanged":True})
            no_v = copy.deepcopy(case["TEXT"])
            del no_v["V"]
            assert audit_geometry_case(no_v)[0] == expected
            result.update(evidence_sufficient=True,oracle_answer={"target_ids":expected},eligible_ids_in_input_order=eligible,
                distances_px=distances,permutation_checks=permutations,missing_geometric_edges_recoverable_from_bbox=True)
        else:
            assert not any(edge[1] == "inside" for edge in case["TEXT"]["V"])
            stadium = next(n for n in case["TEXT"]["E"] if n["category"] == "体育场")
            courts = [n for n in case["TEXT"]["E"] if n["category"] == "网球场"]
            assert len(courts) == 2
            for court in courts:
                a,b,c,d = court["bbox"]
                x1,y1,x2,y2 = stadium["bbox"]
                assert x1<a<c<x2 and y1<b<d<y2
            # Two different semantic completions are compatible with exactly the
            # same geometry and observations. They yield different target sets.
            completion_a = [[courts[0]["id"],"inside",stadium["id"]]]
            completion_b = [[courts[1]["id"],"inside",stadium["id"]]]
            assert {e[0] for e in completion_a} != {e[0] for e in completion_b}
            assert case["expected"]["target_ids"] is None
            result.update(evidence_sufficient=False,oracle_answer={"target_ids":None},
                missing_evidence="Required directed inside semantic edges; bbox cannot replace them",
                ambiguity_witness={"possible_added_edges_A":completion_a,"possible_added_edges_B":completion_b,
                    "different_possible_answers":True},geometric_containment_does_not_resolve_inside=True)
        result["passed"] = True
        results.append(result)
    return {"passed":True,"method":"deterministic lexical retrieval and synthetic-only rule oracle; no LLM",
        "case_count":len(results),"cases":results,
        "limits":"This validates schema, retrieval hits and expected synthetic processing, not model accuracy."}


def validate(write_report=False):
    manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    if write_report and manifest.get("frozen"):
        raise PermissionError("Frozen version is read-only; omit --write-report")
    entries = read_jsonl(HERE / "entries.jsonl")
    registry = read_jsonl(HERE / "sources.jsonl")
    conflicts = read_jsonl(HERE / "conflicts.jsonl")
    assert len(entries) == manifest["entry_count"] == 27
    assert len(registry) == manifest["source_count"]
    assert len({e['id'] for e in entries}) == len(entries)
    assert len({s['id'] for s in registry}) == len(registry)
    assert len({c['id'] for c in conflicts}) == len(conflicts)
    source_map = {s['id']:s for s in registry}
    by_id = {e['id']:e for e in entries}
    required = {'id','task_id','title','type','triggers','applies_when','required_evidence','steps','exceptions','if_missing','sources'}
    for entry in entries:
        assert required <= set(entry)
        assert all(isinstance(entry[k],str) and entry[k] for k in ['id','task_id','title','type','applies_when'])
        assert entry['task_id'] == manifest['task_id']
        assert all(isinstance(entry[k],list) and entry[k] for k in ['triggers','required_evidence','steps','exceptions','if_missing','sources'])
        assert all(isinstance(t,str) and t for t in entry['triggers']+entry['steps']+entry['exceptions']+entry['if_missing'])
        assert all(isinstance(e,dict) and set(e)=={'field','need'} and all(isinstance(v,str) and v for v in e.values()) for e in entry['required_evidence'])
        assert all(dep in by_id and dep != entry['id'] for dep in entry.get('dependencies',[]))
        for ref in entry['sources']:
            source = source_map[ref['source_id']]
            assert ref['path'] == source['path'] and ref['category'] == source['category']
            assert ref['locator'] in {s['locator'] for s in source['segments']}
            assert source['purpose'] not in {'scoring_metadata_only','split_metadata_only'}
    visited=set()
    active=set()
    def check_dependencies(entry_id):
        if entry_id in active:
            raise ValueError(f'Cyclic dependency: {entry_id}')
        if entry_id in visited:
            return
        active.add(entry_id)
        for dep in by_id[entry_id].get('dependencies',[]):
            check_dependencies(dep)
        active.remove(entry_id)
        visited.add(entry_id)
    for entry_id in by_id:
        check_dependencies(entry_id)
    assert len(visited)==len(entries)
    live_source_checks = []
    builder = load_module("build.py","kb_builder_helpers")
    for source in registry:
        original = ROOT / source['path']
        assert original.is_file()
        raw = original.read_bytes()
        assert digest(raw) == source['source_sha256'], f"Live source changed: {source['path']}"
        snapshot = HERE / source['snapshot']
        assert snapshot.is_relative_to(HERE) and digest(snapshot.read_bytes()) == source['snapshot_sha256']
        if source['id']=='SRC-SYSTEM':
            template,count = builder.extract_system_only(original)
            assert count==source['identical_system_messages_verified']
            assert digest(template.encode())==source['segments'][0]['sha256']
            assert snapshot.read_text()==template+'\n'
            assert source['user_content_decoded'] is False and source['sample_ids_decoded'] is False
        else:
            lines=raw.decode('utf-8').splitlines(keepends=True)
            expected_snapshot=[]
            for segment in source['segments']:
                a,b=segment['start_line'],segment['end_line']
                assert 1<=a<=b<=len(lines)
                text=''.join(lines[a-1:b])
                assert digest(text.encode())==segment['sha256']
                expected_snapshot.append(f"# {source['path']}:{a}-{b} :: {segment['locator']}\n{text}\n")
            assert snapshot.read_text()==''.join(expected_snapshot)
        live_source_checks.append({'id':source['id'],'path':source['path'],'exists':True,'source_hash_unchanged':True,'segments_verified':True})
    config=json.loads((HERE/'retrieval_config.json').read_text())
    assert digest((HERE/'entries.jsonl').read_bytes())==manifest['entries_sha256']
    assert digest((HERE/'retrieval_config.json').read_bytes())==manifest['retrieval_config_sha256']
    assert config['seed_top_k']==6 and config['text_assisted_ranking'] is False
    assert all(x in by_id for x in config['always_include'])
    serialized=json.dumps(entries,ensure_ascii=False)
    leak_patterns={
        'scene_node_ids':r'\bo\d{3,}\b',
        'dior_sample_ids':r'dior-\d+',
        'numeric_bbox_examples':r'\[\s*\d+(?:\.\d+)?\s*,\s*\d+(?:\.\d+)?\s*,\s*\d+(?:\.\d+)?\s*,\s*\d+(?:\.\d+)?\s*\]',
        'nonempty_target_id_examples':r'target_ids[^\n]{0,15}\[\s*\\?"',
        'prohibited_result_paths':r'(?:output/runs/|output/qa/|results/|gold_category/|ground_truth\.jsonl)',
    }
    leak_hits={name:re.findall(pattern,serialized) for name,pattern in leak_patterns.items()}
    assert not any(leak_hits.values()),leak_hits
    assert manifest['data_split']['training_examples_used']==0
    assert manifest['data_split']['test_examples_used']==0
    assert all(source['sample_content_used'] is False for source in registry)
    normalized=[]
    for entry in entries:
        text=entry['title']+entry['applies_when']+''.join(entry['steps'])
        text=re.sub(r'\s+','',text)
        normalized.append((entry['id'],text))
    assert len({t for _,t in normalized})==len(normalized)
    near=[]
    intentional={frozenset((f'RGQ-{a:03d}',f'RGQ-{b:03d}')) for a in (6,7,8,9) for b in (6,7,8,9) if a<b}
    intentional.add(frozenset(('RGQ-019','RGQ-020')))
    for index,(left,a) in enumerate(normalized):
        for right,b in normalized[index+1:]:
            ratio=difflib.SequenceMatcher(None,a,b,autojunk=False).ratio()
            ga={a[i:i+3] for i in range(max(0,len(a)-2))}
            gb={b[i:i+3] for i in range(max(0,len(b)-2))}
            jaccard=len(ga&gb)/len(ga|gb) if ga|gb else 0
            if ratio>=.85 or jaccard>=.68:
                known=frozenset((left,right)) in intentional
                near.append({'ids':[left,right],'sequence_ratio':round(ratio,4),'char_trigram_jaccard':round(jaccard,4),
                    'reviewed':known,'decision':'retain independently retrievable opposite predicates/different selection operators' if known else 'needs review'})
    assert all(p['reviewed'] for p in near),near
    selfchecks=run_selfchecks()
    frozen_checks={'frozen':manifest.get('frozen',False),'verified':False}
    if manifest.get('frozen'):
        checksum_path=HERE/'checksums.sha256'
        expected_files=set()
        for line in checksum_path.read_text().splitlines():
            hash_value,rel=line.split('  ',1)
            path=(HERE/rel).resolve()
            assert path.is_relative_to(HERE)
            assert digest(path.read_bytes())==hash_value,f'Frozen file changed: {rel}'
            expected_files.add(rel)
        actual_files={str(p.relative_to(HERE)) for p in HERE.rglob('*') if p.is_file() and p.name!='checksums.sha256'}
        assert actual_files==expected_files,{'unexpected':sorted(actual_files-expected_files),'missing':sorted(expected_files-actual_files)}
        frozen_checks.update(verified=True,file_count=len(expected_files),exact_file_set=True)
    report={
        'passed':True,'entry_count':len(entries),'required_fields_valid':True,'ids_unique':True,
        'validation_phase':'frozen_read_only_recheck' if manifest.get('frozen') else 'pre_freeze_admission',
        'sources_locatable':live_source_checks,'dependency_graph_all_entries_checked':True,
        'near_duplicate_check':{'method':'title+applies_when+steps; SequenceMatcher>=0.85 or character trigram Jaccard>=0.68',
            'exact_duplicates':0,'reviewed_pairs':near,'unreviewed_pairs':0},
        'leakage_check':{'passed':True,'hits':leak_hits,'training_examples_used':0,
            'method':'allowlisted source provenance and pattern scan over entries; no test/gold samples opened',
            'limits':'Heuristic scans cannot prove absence of all semantic leakage; prior test-aware method design is disclosed.'},
        'selfchecks_passed':selfchecks['passed'],'synthetic_case_count':selfchecks['case_count'],
        'frozen_integrity':frozen_checks,'llm_requests':0,'network_requests':0,
        'limitations':['No model effectiveness claim','No independent retrieval benchmark','Unknown source splits were not used as training examples']}
    if write_report:
        (HERE/'selfcheck_results.json').write_text(json.dumps(selfchecks,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        (HERE/'validation_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return report,selfchecks


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--write-report',action='store_true')
    args=parser.parse_args()
    report,_=validate(args.write_report)
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
