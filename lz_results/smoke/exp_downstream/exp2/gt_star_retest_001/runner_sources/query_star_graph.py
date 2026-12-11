"""Project V for supported single-reference distance queries; never solve top-k."""
import ast
import copy
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[1]


class UnsupportedQuery(ValueError):
    pass


def literal_assignment(path,name):
    for node in ast.parse(Path(path).read_text(encoding='utf-8')).body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError(f'Missing {name}')


def resolve_roles(query,entities):
    aliases=literal_assignment(ROOT/'src/rs_agent/agent.py','QUESTION_TERMS')
    display=literal_assignment(ROOT/'src/rs_agent/graph_io.py','DIOR_CATEGORY_ZH')
    match=re.fullmatch(r'(?:找到|找出|标出)(.+?)(最近|最远)的?([一二两三])(?:辆|艘|架|座|块|台|处)([^。？?]+)[。？?]?',query)
    if not match:raise UnsupportedQuery('Only supported direct, single-reference distance-selection queries are accepted')
    prefix,rank,k,target_term=match.groups()
    targets=[cat for cat,terms in aliases.items() if target_term in terms]
    if len(targets)!=1:raise UnsupportedQuery('Ambiguous or unmapped target category')
    found=[]
    for category,terms in aliases.items():
        for term in terms:
            for hit in re.finditer(re.escape(term),prefix):found.append((hit.start(),-len(term),category,term,hit.end()))
    if not found:raise UnsupportedQuery('No supported reference category')
    found.sort();start,_,ref_category,ref_term,end=found[0]
    # Reject additional reference/category mentions, except substring aliases of
    # the same matched noun. No gold, per-image table or solution fields are used.
    if any(not (a>=start and b<=end) for a,_,_,_,b in found):
        raise UnsupportedQuery('Multiple category mentions before distance operator')
    qualifier=prefix[:start];spatial=prefix[end:]
    if qualifier not in {'','那辆','那艘','那座','那块','那台','那个','那架','距离那辆','距那辆',
        '最上方那辆','最上方那艘','最上方那座','最上方那块','最上方那台','最上方那个','最上方那架',
        '最下方那辆','最下方那艘','最下方那座','最下方那块','最下方那台','最下方那个','最下方那架',
        '最左侧那个','最右侧那个','距离最下方那座'}:
        raise UnsupportedQuery('Reference qualifier outside validated syntax')
    if spatial not in {'','的','左上方','右上方','左下方','右下方','左侧','右侧','上方','下方',
        '的左上方','的右上方','的左下方','的右下方','的左侧','的右侧','的上方','的下方'}:
        raise UnsupportedQuery('Nested or unsupported relationship clause')
    ref_display=display.get(ref_category,ref_category)
    target_display=display.get(targets[0],targets[0])
    references=[n for n in entities if n['category']==ref_display]
    if not references:raise UnsupportedQuery('Reference not observed in current E')
    extremum=next((v for v in ['最上方','最下方','最左侧','最右侧'] if v in qualifier),None)
    def center(node):
        a,b,c,d=node['bbox'];return ((a+c)/2,(b+d)/2)
    if extremum:
        axis=1 if extremum in {'最上方','最下方'} else 0
        value=(min if extremum in {'最上方','最左侧'} else max)(center(n)[axis] for n in references)
        references=[n for n in references if center(n)[axis]==value]
    if len(references)!=1:raise UnsupportedQuery('Reference ambiguous; no ID/list-order tie breaker')
    reference=references[0]
    candidates=[n['id'] for n in entities if n['category']==target_display and n['id']!=reference['id']]
    return {'reference_id':reference['id'],'reference_category':ref_display,'reference_query_term':ref_term,
        'reference_extremum':extremum,'target_category':target_display,'target_query_term':target_term,
        'candidate_ids_in_E_order':candidates,'selection_evidence':'query + TEXT.E category/bbox only',
        'candidate_filter':'category and not reference itself only; no spatial/distance/top-k filtering'}


def project_record(record):
    payload=json.loads(record['messages'][1]['content'])
    if set(payload)!={'query','TEXT'} or set(payload['TEXT'])!={'E','V'}:
        raise UnsupportedQuery('Unexpected graph schema')
    roles=resolve_roles(payload['query'],payload['TEXT']['E'])
    candidates=set(roles['candidate_ids_in_E_order']);reference=roles['reference_id']
    edges=payload['TEXT']['V']
    positions=[i for i,e in enumerate(edges) if e[0] in candidates and e[2]==reference]
    projected=copy.deepcopy(payload)
    projected['TEXT']['V']=[copy.deepcopy(edges[i]) for i in positions]
    for node_id in candidates:
        for relation in ['dist_center_px','dist_box_px']:
            assert sum(e[:3]==[node_id,relation,reference] for e in projected['TEXT']['V'])==1
    updated=copy.deepcopy(record)
    updated['messages'][1]['content']=json.dumps(projected,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    assert projected['TEXT']['E']==payload['TEXT']['E'] and projected['query']==payload['query']
    roles.update(full_edge_count=len(edges),projected_edge_count=len(positions),kept_original_V_indices_0based=positions,
        all_E_nodes_and_order_unchanged=True,retained_edge_types='all existing candidate-to-reference types',
        edge_relative_order_unchanged=True,gold_or_expected_target_ids_used=False)
    return updated,roles
