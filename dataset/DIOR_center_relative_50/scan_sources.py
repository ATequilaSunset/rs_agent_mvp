from pathlib import Path
from collections import Counter,defaultdict
import xml.etree.ElementTree as ET
from PIL import Image
import json,hashlib,math
ROOT=Path('/data/lz/DIOR');HBB=ROOT/'Annotations/Horizontal Bounding Boxes';IM=ROOT/'JPEGImages-test'
ids=(ROOT/'ImageSets/Main/test.txt').read_text().split();tr=(ROOT/'ImageSets/Main/train.txt').read_text().split();va=(ROOT/'ImageSets/Main/val.txt').read_text().split()
known={p.stem for p in (ROOT/'samples_650/images_category/test').rglob('*.jpg')}
old39={p.stem for p in (ROOT/'samples_650/gold_category/test').rglob('*.json')}
known32=json.loads(Path('/data/lz/pythonProjects/RS_Agent_MVP/results/exp_downstream/kb_test32_review_002/selection.json').read_text())['image_ids']
normal={'airplane','airport','baseballfield','basketballcourt','bridge','chimney','dam','expresswayservicearea','expresswaytollstation','golffield','groundtrackfield','harbor','overpass','ship','stadium','storagetank','tenniscourt','trainstation','vehicle','windmill'}
def key(s):return ''.join(c for c in s.lower() if c.isalnum())
counts=Counter();raw_names=Counter();obtags=Counter();fields=defaultdict(Counter);issues=[];sizes=Counter();candidates=[];stats=Counter();perclass=Counter();refclass=Counter();pairtypes=Counter();flagged=[]
for iid in ids:
 xp=HBB/(iid+'.xml');ip=IM/(iid+'.jpg')
 if not xp.is_file() or not ip.is_file():issues.append({'id':iid,'missing_xml':not xp.is_file(),'missing_image':not ip.is_file()});continue
 try:
  x=ET.parse(xp).getroot();xmlsize=(int(x.findtext('size/width')),int(x.findtext('size/height')))
  with Image.open(ip) as im: actual=im.size
 except Exception as exc:issues.append({'id':iid,'parse_error':str(exc)});continue
 sizes[str(actual)]+=1; sceneissues=[]
 if x.findtext('filename') != iid+'.jpg':sceneissues.append('filename_mismatch')
 if xmlsize!=actual:sceneissues.append('xml_actual_size_mismatch')
 nodes=[];badflag=False;unknown=False;tiny=False;duplicate=False;unique=set()
 for j,o in enumerate(x.findall('object'),1):
  raw=o.findtext('name','').strip();name=key(raw);raw_names[raw]+=1;unknown|=name not in normal
  for e in o:obtags[e.tag]+=1
  for f in ['difficult','truncated','occluded','pose']:
   e=o.find(f);fields[f][e.text.strip() if e is not None and e.text else '<absent>']+=1
   if f!='pose' and e is not None and e.text and e.text.strip() not in ['0','False','false']:badflag=True
  try:b=[float(o.findtext('bndbox/'+k)) for k in ['xmin','ymin','xmax','ymax']]
  except Exception:sceneissues.append('bbox_parse');continue
  if not all(math.isfinite(v) for v in b) or not (0<=b[0]<b[2]<=actual[0] and 0<=b[1]<b[3]<=actual[1]):sceneissues.append('bbox_invalid')
  if min(b[2]-b[0],b[3]-b[1])<6:tiny=True
  sig=(name,*b)
  if sig in unique:duplicate=True
  unique.add(sig)
  nodes.append({'i':j,'c':name,'b':b,'x':(b[0]+b[2])/2,'y':(b[1]+b[3])/2})
 if unknown:sceneissues.append('unknown_category')
 if badflag:sceneissues.append('nonzero_difficult_truncated_occluded')
 if duplicate:sceneissues.append('exact_duplicate_category_bbox')
 if sceneissues:issues.append({'id':iid,'issues':sorted(set(sceneissues))})
 stats['all_scene_count']+=1;stats['all_object_count']+=len(nodes)
 if 4<=len(nodes)<=20:stats['non_dense_4_to_20']+=1
 if iid in known:stats['prior50_images']+=1;continue
 if sceneissues:continue
 if not 4<=len(nodes)<=20:continue
 stats['fresh_non_dense_clean']+=1
 if tiny:continue
 stats['fresh_non_dense_clean_all_boxes_min_side_6']+=1
 by=defaultdict(list)
 for n in nodes:by[n['c']].append(n)
 options=[]
 for rc,rs in by.items():
  refs=[]
  if len(rs)==1:refs=[('unique',rs[0],None)]
  else:
   for axis,rev,label in [('x',False,'leftmost'),('x',True,'rightmost'),('y',False,'topmost'),('y',True,'bottommost')]:
    order=sorted(rs,key=lambda n:n[axis],reverse=rev);gap=abs(order[0][axis]-order[1][axis])
    if gap>=40:refs.append((label,order[0],gap))
  for rt,r,margin in refs:
   if (r['b'][2]-r['b'][0])*(r['b'][3]-r['b'][1])/(actual[0]*actual[1])>.25:continue
   for cc,cs in by.items():
    cs=[n for n in cs if n['i']!=r['i']]
    if not 3<=len(cs)<=10:continue
    # All candidate centers visibly separated from one another.
    if min(math.hypot(a['x']-b['x'],a['y']-b['y']) for k,a in enumerate(cs) for b in cs[k+1:])<20:continue
    dirs={}
    for name,fn in [('left',lambda n:n['x']<r['x']-20),('right',lambda n:n['x']>r['x']+20),('above',lambda n:n['y']<r['y']-20),('below',lambda n:n['y']>r['y']+20),('upper_left',lambda n:n['x']<r['x']-20 and n['y']<r['y']-20),('upper_right',lambda n:n['x']>r['x']+20 and n['y']<r['y']-20),('lower_left',lambda n:n['x']<r['x']-20 and n['y']>r['y']+20),('lower_right',lambda n:n['x']>r['x']+20 and n['y']>r['y']+20)]:
     subset=[n['i'] for n in cs if fn(n)]
     if 1<=len(subset)<=3:dirs[name]=subset
    if dirs:options.append({'reference_category':rc,'reference_xml_index':r['i'],'reference_type':rt,'reference_extreme_gap_px':margin,'candidate_category':cc,'candidate_count':len(cs),'well_separated_direction_choices':dirs})
 if options:
  candidates.append({'image_id':iid,'object_count':len(nodes),'actual_size':actual,'options':options})
  for c in {o['candidate_category'] for o in options}:perclass[c]+=1
  for c in {o['reference_category'] for o in options}:refclass[c]+=1
  for pair in {(o['reference_category'],o['candidate_category']) for o in options}:pairtypes[' -> '.join(pair)]+=1
stats['strict_candidate_scenes']=len(candidates)
report={'source_root':str(ROOT),'source_split_file':str(ROOT/'ImageSets/Main/test.txt'),'split_file_sha256':hashlib.sha256((ROOT/'ImageSets/Main/test.txt').read_bytes()).hexdigest(),'native_test_count':len(ids),'native_test_unique_count':len(set(ids)),'native_train_count':len(tr),'native_val_count':len(va),'native_test_train_overlap':sorted(set(ids)&set(tr)),'native_test_val_overlap':sorted(set(ids)&set(va)),'HBB_source_dir':str(HBB),'test_image_source_dir':str(IM),'native_test_min_max':[min(ids),max(ids)],'source_coverage':{'expected':len(ids),'xml_found':sum((HBB/(i+'.xml')).is_file() for i in ids),'jpg_found':sum((IM/(i+'.jpg')).is_file() for i in ids)},'prior_exposure':{'conservative_prior50_image_ids':sorted(known),'prior39_task_ids':sorted(old39),'current32_review_ids':known32,'strict_pool_excludes_all_prior50':True},'stats':dict(stats),'raw_category_counts':dict(raw_names),'object_child_tag_counts':dict(obtags),'optional_object_field_counts':{k:dict(v) for k,v in fields.items()},'actual_image_size_counts':dict(sizes),'all_source_issues':issues,'strict_scene_filters':{'max_scene_objects':20,'min_scene_objects':4,'all_bbox_min_side_px':6,'all_bboxes_within_actual_image':True,'exclude_nonzero_optional_flags':True,'exact_duplicate_bbox_category_excluded':True,'reference_unique_or_extreme_gap_px':40,'reference_max_bbox_area_fraction':.25,'candidate_count_excluding_reference':[3,10],'candidate_pairwise_min_center_distance_px':20,'center_direction_separation_margin_px':20,'direction_answer_count_range':[1,3],'note':'Margins are curation filters only; formal new rules must compare original center coordinates without transferring old bbox-boundary or center-to-box distance semantics.'},'strict_scene_candidate_category_counts':dict(perclass),'strict_scene_reference_category_counts':dict(refclass),'strict_scene_pair_type_counts':dict(pairtypes),'strict_scenes':candidates,'limitations':['Visual annotation correctness (merged instances/misclassification/omissions) cannot be certified from XML; all selected scenes need image review.','Native split membership does not establish whether Qwen pretraining included these images; labels record local experiment exposure only.','No detector graph, old gold answers or selection rules used.','No containment questions or predicates are proposed; sample geometry above uses center-to-center relative position only.']}
out=Path('/tmp/center50_source_audit.json');out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'report':str(out),'source_coverage':report['source_coverage'],'split_counts':[len(tr),len(va),len(ids)],'split_overlap':[len(report['native_test_train_overlap']),len(report['native_test_val_overlap'])],'stats':dict(stats),'issues':len(issues),'issue_examples':issues[:10],'category_counts':dict(perclass),'reference_counts':dict(refclass),'optional_fields':report['optional_object_field_counts'],'sizes':dict(sizes)},ensure_ascii=False))


# Export the broader full-object pool. Unlike the conservative strict list above,
# retain locally seen scenes and mark their provenance, including required 12995.
report=json.loads(Path('/tmp/center50_source_audit.json').read_text())
bad={x['id'] for x in report['all_source_issues']}
old50=set(report['prior_exposure']['conservative_prior50_image_ids'])
old39=set(report['prior_exposure']['prior39_task_ids'])
old32=set(report['prior_exposure']['current32_review_ids'])
pool=[];historical=Counter()
for iid in ids:
 if iid in bad:continue
 xp=HBB/(iid+'.xml');x=ET.parse(xp).getroot();objects=x.findall('object')
 if not 4<=len(objects)<=22:continue
 ns=[]
 for j,o in enumerate(objects,1):
  raw=o.findtext('name').strip();b=[float(o.findtext('bndbox/'+k)) for k in ['xmin','ymin','xmax','ymax']]
  ns.append({'id':f'o{j:03d}','xml_object_index_1based':j,'category':raw,'category_key':key(raw),'bbox':b,'center':[(b[0]+b[2])/2,(b[1]+b[3])/2],'difficult':o.findtext('difficult'),'truncated':o.findtext('truncated'),'pose':o.findtext('pose'),'min_bbox_side_px':min(b[2]-b[0],b[3]-b[1])})
 exposure={'prior_samples650_test_image':iid in old50,'prior39_end_to_end_task':iid in old39,'prior32_review_member':iid in old32,'user_required_known_control':iid=='12995'}
 historical['old50' if iid in old50 else 'fresh_to_local_samples650']+=1
 pool.append({'image_id':iid,'native_split':'test','source_image':str(IM/(iid+'.jpg')),'source_xml':str(xp),'xml_sha256':hashlib.sha256(xp.read_bytes()).hexdigest(),'image_size':{'width':int(x.findtext('size/width')),'height':int(x.findtext('size/height'))},'actual_size_verified_by':'/tmp/center50_source_audit.json: native-all-test pass; rejects every XML/actual-size mismatch','object_count':len(ns),'historical_exposure':exposure,'category_counts':dict(Counter(n['category_key'] for n in ns)),'all_source_bboxes_valid':True,'all_XML_objects_preserved':True,'all_bbox_min_side_ge_6':all(n['min_bbox_side_px']>=6 for n in ns),'nodes':ns})
pool_path=Path('/tmp/center50_scene_pool.jsonl')
pool_path.write_text(''.join(json.dumps(s,ensure_ascii=False,separators=(',',':'))+'\n' for s in pool))
sets={k:set((ROOT/'ImageSets/Main'/f'{k}.txt').read_text().split()) for k in ['train','val','trainval','test']}
xs={p.stem for p in HBB.glob('*.xml')};it={p.stem for p in IM.glob('*.jpg')};itr={p.stem for p in (ROOT/'JPEGImages-trainval').glob('*.jpg')}
report['source_set_crosschecks']={'train_val_overlap':len(sets['train']&sets['val']),'trainval_exactly_union':sets['trainval']==sets['train']|sets['val'],'HBB_xml_count':len(xs),'HBB_exactly_trainval_test_union':xs==sets['trainval']|sets['test'],'test_jpg_count':len(it),'test_jpg_set_exact_split':it==sets['test'],'trainval_jpg_count':len(itr),'trainval_jpg_set_exact_split':itr==sets['trainval']}
report['split_files']={k:{'path':str(ROOT/'ImageSets/Main'/f'{k}.txt'),'sha256':hashlib.sha256((ROOT/'ImageSets/Main'/f'{k}.txt').read_bytes()).hexdigest(),'unique_id_count':len(v)} for k,v in sets.items()}
report['companion_scene_pool']={'path':str(pool_path),'scene_count':len(pool),'all_XML_object_count':sum(s['object_count'] for s in pool),'scene_object_count_range':[4,22],'prior50_scene_count':historical['old50'],'not_in_prior50_scene_count':historical['fresh_to_local_samples650'],'historical_exposure_exclusion':False,'required_known_control_12995_included':any(s['image_id']=='12995' for s in pool),'note':'This broader pool supersedes the strict exclusion-only list for actual curation; retain 12995 as an explicitly seen semantic-check control, and preferably choose 49 other images outside all prior50.'}
report['invalid_bbox_details']=[]
for issue in report['all_source_issues']:
 if 'bbox_invalid' not in issue.get('issues',[]):continue
 iid=issue['id'];x=ET.parse(HBB/(iid+'.xml')).getroot();w=int(x.findtext('size/width'));h=int(x.findtext('size/height'))
 for j,o in enumerate(x.findall('object'),1):
  b=[float(o.findtext('bndbox/'+k)) for k in ['xmin','ymin','xmax','ymax']]
  if not(0<=b[0]<b[2]<=w and 0<=b[1]<b[3]<=h):report['invalid_bbox_details'].append({'image_id':iid,'xml_object_index_1based':j,'category':o.findtext('name'),'bbox':b,'xml_size':[w,h]})
report['recommended_target_category_quota']={'airplane':6,'vehicle':6,'ship':6,'baseballfield':6,'basketballcourt':6,'tenniscourt':6,'storagetank':6,'windmill':6,'bridge':2}
report['recommended_quota_note']='Availability-driven suggestion, sum50; relax for visual annotation quality. 12995 can count in airplane six. Ten pure direction + forty center-to-center distance top-k are stratified independently.'
Path('/tmp/center50_source_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'pool':str(pool_path),'scenes':len(pool),'objects':sum(s['object_count'] for s in pool),'historical':dict(historical)},ensure_ascii=False))
