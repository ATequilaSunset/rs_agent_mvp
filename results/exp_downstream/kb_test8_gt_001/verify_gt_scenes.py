"""Independent post-run oracle: query + XML geometry first, gold comparison last."""
import ast
import hashlib
import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def assignment(path,name):
    for node in ast.parse(path.read_text(encoding='utf-8')).body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in node.targets):
            return ast.literal_eval(node.value)
    raise ValueError(name)


def center(node):
    a,b,c,d=node['bbox']
    return ((a+c)/2,(b+d)/2)


def independent_edges(nodes):
    edges=[]
    for subject in sorted(nodes,key=lambda n:n['id']):
        cx,cy=center(subject)
        for reference in sorted(nodes,key=lambda n:n['id']):
            if subject['id']==reference['id']:continue
            a,b,c,d=reference['bbox'];rx,ry=center(reference)
            for relation,applies in [('left',cx<a),('right',cx>c),('above',cy<b),('below',cy>d)]:
                if applies:edges.append([subject['id'],relation,reference['id']])
            edges.append([subject['id'],'dist_center_px',reference['id'],round(math.hypot(cx-rx,cy-ry),6)])
            edges.append([subject['id'],'dist_box_px',reference['id'],round(math.hypot(max(a-cx,0,cx-c),max(b-cy,0,cy-d)),6)])
    return edges


def query_only_oracle(query,nodes,aliases,zh):
    rank_match=re.search(r'(最近|最远)的?([一二两三])(?:辆|艘|架|座|块|台|处)(.+?)[。？?]?$',query)
    assert rank_match,query
    rank,k_text,target_term=rank_match.groups();target_term=target_term.rstrip('。？?')
    target_categories=[category for category,terms in aliases.items() if target_term in terms]
    assert len(target_categories)==1,(query,target_categories)
    target=target_categories[0]
    prefix=query[:rank_match.start()]
    matches=[]
    for category,terms in aliases.items():
        for term in terms:
            for match in re.finditer(re.escape(term),prefix):matches.append((match.start(),-len(term),category,term,match.end()))
    assert matches,query
    matches.sort();_,_,ref_category,ref_term,ref_end=matches[0]
    ref_qualifier=prefix[:matches[0][0]]
    spatial_phrase=prefix[ref_end:]
    direction=next((d for d in ['左上方','右上方','左下方','右下方','左侧','右侧','上方','下方'] if d in spatial_phrase),None)
    refs=[n for n in nodes if n['category']==zh.get(ref_category,ref_category)]
    assert refs,(query,ref_category)
    kind=next((token for token in ['最上方','最下方','最左侧','最右侧'] if token in ref_qualifier),None)
    if kind:
        axis=1 if kind in ['最上方','最下方'] else 0
        value=(min if kind in ['最上方','最左侧'] else max)(center(n)[axis] for n in refs)
        refs=[n for n in refs if center(n)[axis]==value]
    assert len(refs)==1,(query,refs)
    ref=refs[0];a,b,c,d=ref['bbox'];rx,ry=center(ref)
    conditions={'左上方':['left','above'],'右上方':['right','above'],'左下方':['left','below'],'右下方':['right','below'],
        '左侧':['left'],'右侧':['right'],'上方':['above'],'下方':['below'],None:[]}[direction]
    eligible=[]
    for node in nodes:
        if node['id']==ref['id'] or node['category']!=zh.get(target,target):continue
        cx,cy=center(node)
        predicates={'left':cx<a,'right':cx>c,'above':cy<b,'below':cy>d}
        if not all(predicates[p] for p in conditions):continue
        distance=math.hypot(max(a-cx,0,cx-c),max(b-cy,0,cy-d)) if conditions else math.hypot(cx-rx,cy-ry)
        eligible.append({'id':node['id'],'distance_unrounded':distance,'bbox':node['bbox'],'category':node['category']})
    eligible.sort(key=lambda n:n['distance_unrounded'],reverse=rank=='最远')
    k={'一':1,'二':2,'两':2,'三':3}[k_text]
    assert len(eligible)>=k
    assert len(eligible)==k or eligible[k-1]['distance_unrounded']!=eligible[k]['distance_unrounded']
    return {'query_reference_term':ref_term,'query_target_term':target_term,'reference_category':ref_category,
        'target_category':target,'reference_qualifier':kind,'direction':direction,'rank':rank,'k':k,
        'reference_id':ref['id'],'eligible':eligible,'expected_ids':[n['id'] for n in eligible[:k]],
        'reference_unique':True,'boundary_tie':False,'uses_gold_landmark_or_answer_for_derivation':False}


def main():
    plan=read(HERE/'plan.json')
    for s in plan['samples']:
        for c in s['cases']:
            assert read(HERE/'samples'/s['sample_id']/c['condition']/'request_attempt.json')['status']!='in_progress'
    aliases=assignment(ROOT/'src/rs_agent/agent.py','QUESTION_TERMS')
    zh=assignment(ROOT/'src/rs_agent/graph_io.py','DIOR_CATEGORY_ZH')
    checks=[]
    for sample in plan['samples']:
        record=read(HERE/'samples'/sample['sample_id']/'input_record.json')
        payload=json.loads(record['messages'][1]['content']);graph=payload['TEXT']
        expected_nodes=[]
        for index,obj in enumerate(ET.parse(sample['source_xml']).getroot().findall('object'),1):
            category=obj.findtext('name').strip();box=obj.find('bndbox')
            expected_nodes.append({'id':f'o{index:03d}','category':zh.get(category,category),
                'bbox':[int(box.findtext(k)) for k in ['xmin','ymin','xmax','ymax']]})
        assert graph['E']==expected_nodes
        assert graph['V']==independent_edges(expected_nodes)
        oracle=query_only_oracle(payload['query'],expected_nodes,aliases,zh)
        # Only after deriving from query + input graph do we consult answer fields.
        gold=read(sample['source_gold_json']);by_id={n['id']:n for n in expected_nodes}
        computed={(by_id[i]['category'],tuple(by_id[i]['bbox'])) for i in oracle['expected_ids']}
        expected={(zh.get(n['category'],n['category']),tuple(n['bbox'])) for n in gold['answer']['objects']}
        assert computed==expected and len(computed)==gold['answer']['count']
        ref=by_id[oracle['reference_id']]
        assert ref['category']==zh.get(gold['landmark']['category'],gold['landmark']['category'])
        assert ref['bbox']==gold['landmark']['bbox']
        checks.append({'sample_id':sample['sample_id'],'full_xml_nodes_exact':True,'all_geometric_edges_independently_recomputed':True,
            'query_only_reference_and_topk':oracle,'post_derivation_gold_bbox_set_exact_match':True})
    report={'passed':True,'method':'independent standard-library XML/geometry implementation; query roles parsed before gold comparison',
        'upstream_detector_outputs_used':False,'all_eight_query_references_unique':True,'all_eight_query_only_answers_exactly_match_gold':True,
        'category_alias_source':'src/rs_agent/agent.py::QUESTION_TERMS (read-only audit, not injected into requests or frozen KB)',
        'alias_source_sha256':hashlib.sha256((ROOT/'src/rs_agent/agent.py').read_bytes()).hexdigest(),
        'node_and_edge_counts':{'nodes':sum(len(read(HERE/'samples'/s['sample_id']/'xml_node_mapping.json')) for s in plan['samples']),
            'edges':sum(s['edges'] for s in plan['samples'])},'checks':checks}
    (HERE/'independent_gt_verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'passed':True,'samples':len(checks),'all_exact_gold_match':True},ensure_ascii=False))


if __name__=='__main__':main()
