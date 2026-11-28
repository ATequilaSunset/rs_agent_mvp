"""Offline rule replay for the 19 answer-covered DIOR questions; no model requests.
Gold landmark boxes are used only to validate the reference selected from graph.
"""
import json, math, re, sys
from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET

sys.path.insert(0, '/data/lz/pythonProjects/RS_Agent_MVP/src')
from rs_agent.evaluation import _category, _iou, _matches

ROOT=Path('/data/lz/pythonProjects/RS_Agent_MVP')
def read(rel): return [json.loads(l) for l in (ROOT/rel).read_text().splitlines() if l.strip()]
gold={r['sample_id']:r for r in read('dataset/DIOR_650/ground_truth.jsonl')}
graphs={r['id']:json.loads(r['messages'][1]['content']) for r in read('output/runs/dior39_001/graph.jsonl')}
comparisons=read('output/qa/dior39_qwen3_001/comparisons.jsonl')
ALIASES={name:name for name in ['飞机','机场','棒球场','篮球场','桥梁','烟囱','水坝','高速公路服务区','高速公路收费站','高尔夫球场','田径场','港口','立交桥','船','体育场','储罐','网球场','火车站','车','风车']}
ALIASES.update({'船只':'船','车辆':'车','汽车':'车','大坝':'水坝'})
def center(n):
 b=n['bbox']; return ((b[0]+b[2])/2,(b[1]+b[3])/2)
def matches_exact(nodes, targets): return len(nodes)==len(targets)==len(_matches(nodes, targets,.5))
def allowed(n,lm,rule):
 x,y=center(n); b=lm['bbox']; s=rule['spatial_filter']
 for condition in ['x坐标小于地标框的xmin','x坐标大于地标框的xmax','y坐标小于地标框的ymin','y坐标大于地标框的ymax']:
  if condition in s:
   ok={'x坐标小于地标框的xmin': x<b[0], 'x坐标大于地标框的xmax':x>b[2], 'y坐标小于地标框的ymin':y<b[1], 'y坐标大于地标框的ymax':y>b[3]}[condition]
   if not ok:return False
 return n['id']!=lm['id']
def dist(n,lm,rule):
 x,y=center(n); b=lm['bbox']
 if '框中心到地标标注框中心' in rule['distance_metric']:
  a,c=center(lm); return math.hypot(x-a,y-c)
 return math.hypot(max(b[0]-x,0,x-b[2]),max(b[1]-y,0,y-b[3]))

results=[]
for comparison in comparisons:
 if not comparison['graph_answer_coverage']['all_gold_answer_nodes_available']:continue
 sid=comparison['sample_id']; g=gold[sid]; graph=graphs[sid]; nodes=graph['TEXT']['E']; q=graph['query']; rule=g['selection_rule']
 mentions=sorted([(q.index(a),-len(a),v,a) for a,v in ALIASES.items() if a in q])
 if not mentions: raise AssertionError(q)
 idx,_,ref_cat,ref_phrase=mentions[0]
 prefix=q[:idx]
 ref_nodes=[n for n in nodes if _category(n['category'])==ref_cat]
 selector=next((s for s in ['最上方','最下方','最左侧','最右侧'] if s in prefix),'unique')
 row={'sample_id':sid,'question':q,'reference_category_from_question':ref_cat,'reference_selector':selector,
      'reference_candidate_ids':[n['id'] for n in ref_nodes], 'llm_correct':comparison['answer_set_correct'], 'llm_ids':comparison['pred_target_ids']}
 if not ref_nodes:
  row.update(reason='reference_category_missing',graph_solvable=False)
  results.append(row);continue
 if selector=='unique' and len(ref_nodes)!=1:
  row.update(reason='reference_ambiguous',graph_solvable=False)
  results.append(row);continue
 if selector=='unique':lm=ref_nodes[0]
 else:
  axis=1 if selector in ['最上方','最下方'] else 0
  descending=selector in ['最下方','最右侧']
  ordered=sorted(ref_nodes,key=lambda n:(-center(n)[axis] if descending else center(n)[axis],center(n)[0],n['id']))
  lm=ordered[0]
  if len(ordered)>1 and abs(center(ordered[0])[axis]-center(ordered[1])[axis])<1e-9 and '并列' not in q:
   row.update(reason='reference_extreme_tie_unspecified',graph_solvable=False)
   results.append(row);continue
 # Gold landmark is used only AFTER selection from the question and graph.
 row['selected_reference']={k:lm[k] for k in ['id','category','bbox']}
 row['reference_category_matches_gold']=ref_cat==_category(g['landmark']['category'])
 row['selected_reference_iou']=_iou(lm['bbox'],g['landmark']['bbox']) if row['reference_category_matches_gold'] else 0
 correct_ref_nodes=[n for n in ref_nodes if _iou(n['bbox'],g['landmark']['bbox'])>=.5]
 row['correct_reference_available_for_validation']=bool(correct_ref_nodes)
 row['correct_reference_ids_for_validation']=[n['id'] for n in correct_ref_nodes]
 candidates=[n for n in nodes if _category(n['category'])==_category(rule['candidate_category']) and allowed(n,lm,rule)]
 farthest='从大到小' in rule['selection']
 ranked=sorted(candidates,key=lambda n:(-dist(n,lm,rule) if farthest else dist(n,lm,rule),n['id']))
 selected=ranked[:rule['top_k']]
 row['graph_candidate_ranking']=[{'id':n['id'],'distance':dist(n,lm,rule),'bbox':n['bbox']} for n in ranked]
 row['rule_ids']=[n['id'] for n in selected]
 row['rule_matches_gold']=matches_exact(selected,g['answer']['objects'])
 row['graph_solvable']=row['selected_reference_iou']>=.5 and row['rule_matches_gold']
 row['llm_equals_rule_set']=comparison['pred_target_ids'] is not None and set(comparison['pred_target_ids'])==set(row['rule_ids'])
 answer_matches=_matches(nodes,g['answer']['objects'],.5)
 row['matched_gold_answer_ids']=[nodes[m['pred_index']]['id'] for m in answer_matches]
 row['answer_nodes_passing_filter']=[n['id'] for n in candidates if n['id'] in row['matched_gold_answer_ids']]
 if row['selected_reference_iou']<.5:
  row['reason']='reference_selector_changed' if correct_ref_nodes else 'reference_missing_or_mislocalized'
 elif row['rule_matches_gold']:row['reason']='graph_solvable'
 elif len(row['answer_nodes_passing_filter'])<len(g['answer']['objects']):row['reason']='geometry_filter_displaces_answer'
 else:row['reason']='candidate_ranking_displaces_answer'
 # Annotation only diagnoses already-selected candidates; never selects a
 # reference, recomputes graph distances or changes a rule-decoded answer.
 xml_path=Path(g['sources']['annotation'])
 annotation=ET.parse(xml_path).getroot()
 objects=[]
 for obj in annotation.findall('object'):
  box=obj.find('bndbox')
  objects.append({'category':obj.findtext('name'),'bbox':[float(box.findtext(k)) for k in ['xmin','ymin','xmax','ymax']]})
 row['selected_candidate_annotation_validation']=[]
 for n in selected:
  eligible=[o for o in objects if _category(o['category'])==_category(n['category'])]
  row['selected_candidate_annotation_validation'].append({'id':n['id'],'best_iou_full_annotation':max((_iou(n['bbox'],o['bbox']) for o in eligible),default=0),'is_gold_answer_match':bool(_matches([n],g['answer']['objects'],.5))})
 results.append(row)

out=ROOT/'output/qa/dior39_qwen3_001/graph_solvability_audit.json'
summary={'audited_fully_covered_count':len(results),'reason_counts':dict(Counter(r['reason'] for r in results)),
         'graph_solvable':sum(r['graph_solvable'] for r in results),
         'pure_llm_wrong_among_solvable':sum(r['graph_solvable'] and not r['llm_correct'] for r in results),
         'llm_correct_among_solvable':sum(r['graph_solvable'] and r['llm_correct'] for r in results),
         'llm_correct_despite_graph_failure':sum(not r['graph_solvable'] and r['llm_correct'] for r in results)}
out.write_text(json.dumps({'summary':summary,'rows':results},ensure_ascii=False,indent=2)+'\n')
print(json.dumps(summary,ensure_ascii=False))
print('AUDIT',out)
