"""Independent checks from original XML and query, without an LLM or task gold."""
import csv
import hashlib
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

from PIL import Image

sys.dont_write_bytecode=True
OUT=Path(__file__).resolve().parent
LABELS={'飞机':'airplane','车':'vehicle','船':'ship','棒球场':'baseballfield','篮球场':'basketballcourt',
        '网球场':'tenniscourt','储罐':'storagetank','风力发电机':'windmill','桥梁':'bridge',
        '烟囱':'chimney','水坝':'dam','田径场':'groundtrackfield','立交桥':'overpass','体育场':'stadium',
        '机场':'airport','高速公路服务区':'expressway-service-area','高速公路收费站':'expressway-toll-station',
        '高尔夫球场':'golffield','港口':'harbor','火车站':'trainstation'}
DIRECTION=r'左上方|右上方|左下方|右下方|左侧|右侧|上方|下方'


def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def rows(path):return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def resolve(query,nodes,return_details=False):
    pure=re.fullmatch(r'标出(.+?)('+DIRECTION+r')的所有(.+)。',query)
    distance=re.fullmatch(r'找到(?:图中)?(.+?)('+DIRECTION+r')(?:、距离这(辆|艘|架|座|块|个|台|处)(.+?))?(最近|最远)的([一两三])(?:辆|艘|架|座|块|个|台|处)(.+)。',query)
    repeated_unit=repeated_category=None
    if pure:refterm,direction,target=pure.groups();rank=None;k=None
    else:
        assert distance,query
        refterm,direction,repeated_unit,repeated_category,rank,number,target=distance.groups();k={'一':1,'两':2,'三':3}[number]
    match=re.fullmatch(r'(最上方|最下方|最左侧|最右侧)?那(辆|艘|架|座|块|个|台|处)(.+)',refterm)
    assert match,refterm
    extreme,refunit,refcat=match.groups()
    if repeated_category is not None:assert (repeated_unit,repeated_category)==(refunit,refcat),'Distance phrase refers to a different category or object type.'
    refs=[n for n in nodes if n['category']==refcat]
    if extreme:
        axis=1 if extreme in ['最上方','最下方'] else 0
        scores=[n['center'][axis] for n in refs];best=(min if extreme in ['最上方','最左侧'] else max)(scores)
        refs=[n for n in refs if n['center'][axis]==best]
    assert len(refs)==1,(query,refs)
    ref=refs[0];candidates=[n for n in nodes if n['category']==target and n['id']!=ref['id']]
    def eligible(n):
        x,y=n['center'];rx,ry=ref['center']
        return (('左' not in direction or x<rx) and ('右' not in direction or x>rx)
                and ('上' not in direction or y<ry) and ('下' not in direction or y>ry))
    filtered=[n for n in candidates if eligible(n)]
    if rank:filtered.sort(key=lambda n:(n['center'][0]-ref['center'][0])**2+(n['center'][1]-ref['center'][1])**2,reverse=rank=='最远');filtered=filtered[:k]
    result=(ref,candidates,[n['id'] for n in filtered])
    if return_details:return (*result,{'direction':direction,'rank':rank,'top_k':k,'reference_category':refcat,'target_category':target})
    return result


class Links(HTMLParser):
    def __init__(self):super().__init__();self.links=[]
    def handle_starttag(self,tag,attrs):
        self.links.extend(v for k,v in attrs if k in ['src','href'] and v and not v.startswith(('http','#','data:')))


def main():
    graphs=rows(OUT/'graph.jsonl');full=rows(OUT/'full_graphs.jsonl');golds=rows(OUT/'ground_truth.jsonl');tasks=rows(OUT/'tasks.jsonl')
    assert all(len(r)==50 for r in [graphs,full,golds,tasks])
    assert len([p for p in (OUT/'samples').iterdir() if p.is_dir()])==50
    assert len({r['id'] for r in graphs})==50 and len({t['image_id'] for t in tasks})==50
    assert {r['id'] for r in graphs}=={g['sample_id'] for g in golds}
    by_gold={g['sample_id']:g for g in golds};by_full={r['id']:r for r in full};by_task={t['sample_id']:t for t in tasks}
    image_hashes=[];dhashes=[];case_reports=[];edge_count=0
    for record in graphs:
        sid=record['id'];sample=OUT/'samples'/sid;gold=by_gold[sid];task=by_task[sid]
        payload=json.loads(record['messages'][1]['content']);E=payload['TEXT']['E'];V=payload['TEXT']['V']
        assert payload['query']==gold['question']==task['question']==read(sample/'question.json')['question']
        assert set(payload)=={'query','TEXT'} and set(payload['TEXT'])=={'E','V'}
        assert set(record)=={'id','messages'} and len(record['messages'])==2
        assert record['messages'][0]['content']==(OUT/'system_prompt.txt').read_text().rstrip('\n')
        objects=ET.parse(sample/'annotation.xml').getroot().findall('object')
        assert len(objects)==len(E)==len(read(sample/'all_xml_objects.json'))
        source=read(sample/'review_metadata.json')
        assert sha(sample/'annotation.xml')==sha(Path(source['source_xml']))==source['source_sha256']['xml']
        assert sha(sample/'original.jpg')==sha(Path(source['source_image']))==source['source_sha256']['image']
        for i,(obj,node,raw) in enumerate(zip(objects,E,read(sample/'all_xml_objects.json')),1):
            b=[float(obj.findtext('bndbox/'+k)) for k in ['xmin','ymin','xmax','ymax']]
            assert node['id']==f'o{i:03d}' and node['bbox']==raw['bbox']==b
            assert raw['category']==obj.findtext('name').strip()
            assert LABELS[node['category']]==raw['category_key']
            assert node['center']==raw['center']==[(b[0]+b[2])/2,(b[1]+b[3])/2]
            assert set(node)=={'id','category','bbox','center'}
        ref,candidates,expected,parsed=resolve(payload['query'],E,return_details=True)
        direction_key={'左侧':'left','右侧':'right','上方':'above','下方':'below','左上方':'left_above','右上方':'right_above','左下方':'left_below','右下方':'right_below'}[parsed['direction']]
        assert direction_key==task['direction']==gold['selection_rule']['direction']
        assert expected==gold['answer']['target_ids']==task['answer_ids'],(sid,expected,gold['answer'])
        assert ref['id']==gold['reference']['id']==task['reference_id']
        assert len(expected)==gold['answer']['count']
        efull=json.loads(by_full[sid]['messages'][1]['content'])['TEXT']
        assert efull['E']==E and efull==read(sample/'full_TEXT.json')
        by_id={n['id']:n for n in E};seen={}
        for e in efull['V']:
            a,rel,b=e[:3];assert a!=b and a in by_id and b in by_id
            x,y=by_id[a]['center'];rx,ry=by_id[b]['center'];key=(a,rel,b);assert key not in seen;seen[key]=e
            if rel=='dist_center_px':assert len(e)==4 and math.isclose(e[3],math.sqrt((x-rx)**2+(y-ry)**2),rel_tol=1e-12,abs_tol=1e-10)
            else:
                assert len(e)==3 and {'left':x<rx,'right':x>rx,'above':y<ry,'below':y>ry}[rel]
        for a in E:
            for b in E:
                if a['id']==b['id']:continue
                x,y=a['center'];rx,ry=b['center']
                for rel,truth in [('left',x<rx),('right',x>rx),('above',y<ry),('below',y>ry),('dist_center_px',True)]:
                    assert ((a['id'],rel,b['id']) in seen)==truth
        candidate_ids={n['id'] for n in candidates}
        assert V==[e for e in efull['V'] if e[0] in candidate_ids and e[2]==ref['id']]
        assert payload['TEXT']==read(sample/'TEXT.json')
        assert all(sum(e[0]==n['id'] and e[1]=='dist_center_px' and e[2]==ref['id'] for e in V)==1 for n in candidates)
        edge_count+=len(V)
        with Image.open(sample/'original.jpg') as im:
            assert {'width':im.width,'height':im.height}==read(sample/'question.json')['image_size']
            gray=im.convert('L').resize((9,8));pixels=list(gray.get_flattened_data() if hasattr(gray,'get_flattened_data') else gray.getdata());bits=0
            for y in range(8):
                for x in range(8):bits=(bits<<1)|int(pixels[y*9+x]>pixels[y*9+x+1])
            dhashes.append((sid,bits))
        image_hashes.append(sha(sample/'original.jpg'))
        case_reports.append({'sample_id':sid,'objects':len(E),'reference_from_query':ref['id'],'candidate_count':len(candidates),'expected_ids':expected,'gold_matches_query_oracle':True,'all_XML_objects_preserved':True,'candidate_relations_complete':True})
    assert len(set(image_hashes))==50,'Duplicate original image bytes.'
    near_duplicates=[]
    for i,(a,ha) in enumerate(dhashes):
        for b,hb in dhashes[i+1:]:
            distance=(ha^hb).bit_count()
            if distance<=4:near_duplicates.append({'a':a,'b':b,'dhash_distance':distance})
    parser=Links();parser.feed((OUT/'index.html').read_text());missing=[link for link in parser.links if not (OUT/link).is_file()];assert not missing,missing
    pictures=list(OUT.rglob('*.png'))+list(OUT.rglob('*.jpg'))
    for picture in pictures:
        with Image.open(picture) as im:im.verify()
    with (OUT/'review_checklist.csv').open(encoding='utf-8-sig',newline='') as f:csvrows=list(csv.DictReader(f))
    assert len(csvrows)==50 and {r['图号'] for r in csvrows}=={t['image_id'] for t in tasks}
    stats=read(OUT/'statistics.json');assert stats['containment_task_count']==0 and stats['sample_count']==50
    assert Counter(t['rank'] or 'all_matching' for t in tasks)=={'nearest':20,'farthest':20,'all_matching':10}
    report={'passed':True,'sample_count':50,'unique_image_count':50,'case_reports':case_reports,
            'all_query_oracles_match_gold':True,'all_graph_relations_verified_against_center_geometry':True,
            'query_relevant_edge_count':edge_count,'all_XML_objects_preserved':True,
            'source_image_and_XML_hashes_match':True,'html_local_links_checked':len(parser.links),
            'images_verified':len(pictures),'exact_duplicate_images':0,'perceptual_near_duplicate_candidates':near_duplicates,
            'containment_tasks':0,'inference_performed':False,'human_review_status':'pending'}
    Path(OUT/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='case_reports'},ensure_ascii=False))


if __name__=='__main__':main()
