"""Compute report comparisons on new extraction results only. No answer model calls."""
import json,math,itertools,re
from pathlib import Path as P
from collections import Counter
import numpy as np
from scipy.optimize import linear_sum_assignment
def read(path): return json.loads(P(path).read_text())
names=read('scripts/categories.json')
names.update({'river_corridor':'河流区域','road_surface':'道路区域','riverchannel':'河道','windturbine':'风机','expressway-service-area':'高速公路服务区'})
dirs={'above':'上方','below':'下方','left':'左侧','right':'右侧','left_above':'左上方','left_below':'左下方','right_above':'右上方','right_below':'右下方','upper_left':'左上','upper_right':'右上','lower_left':'左下','lower_right':'右下'}
mods={'top':'最上方的','bottom':'最下方的','leftmost':'最左侧的','rightmost':'最右侧的','unique':''}
cn=dict(l.split(' ',1) for l in P('scripts/zh.txt').read_text().splitlines() if l)
def tr(k,L):
    if k in cn:return cn[k]
    ref=mods[L['reference_mode']]+name(L['reference_category'])
    target=name(L['target_category'])
    rel=dirs[L['direction']]
    if not L.get('rank'): return f'标出{ref}{rel}的所有{target}。'
    size=L['top_k']
    quant={'ship':'艘','windmill':'台','airplane':'架','vehicle':'辆','bridge':'座'}.get(L['target_category'],'个')
    rank='最远' if L['rank']=='farthest' else '最近'
    return f'在{ref}{rel}，找出与它中心距离{rank}的 {size} {quant}{target}。'
def name(c):return names.get(c,c)
def ident(o):return str(int(o['id'][1:])).zfill(2)
def ids(obs):return '、'.join(ident(o) for o in obs)+' 号' if obs else '无'
def center(o):return o['center']
def dist(a,b):return math.dist(center(a),center(b))
def iou(a,b):
    area=lambda r:(r[2]-r[0])*(r[3]-r[1])
    i=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return i/(area(a)+area(b)-i)
def match(A,B):
    if not A or not B:return []
    t=np.array([[iou(a,b) for b in B] for a in A])
    x,y=linear_sum_assignment((t>=.5)*(len(A)+1)+t,maximize=True)
    return [(int(i),int(j),float(t[i,j])) for i,j in zip(x,y)]
def boxtext(b):return '['+', '.join(f'{u:g}' for u in b)+']'
def boxes(ans):return ans.get('bboxes',[a['bbox'] for a in ans.get('objects',[])])
def scalar(a):
    if boxes(a):return '、'.join('`'+boxtext(b)+'`' for b in boxes(a))
    if 'counts' in a:
        d={'blue_purple_tennis':'蓝紫色网球场','orange_red_basketball':'橙红色篮球场','occupied':'已占用','vacant':'空闲','northeast':'东北侧','southwest':'西南侧','total':'合计'}
        return '，'.join(f'{d.get(k,k)} {v}' for k,v in a['counts'].items())
    key,x=next(iter(a.items()))
    if key=='value':return '是' if x else '否'
    if isinstance(x,str):return dirs.get(x,{'red':'红色','square':'正方形','circle':'圆形','bridge':'桥梁','dam':'大坝'}.get(x,x))
    unit={'distance_px':' 像素','distance_m':' 米','area_px2':' 平方像素','angle_deg':'°','percentage':'%','area_difference_px2':' 平方像素'}.get(key,'')
    return (f'{x:.2f}' if isinstance(x,float) else str(x))+unit
def where(a,b,d):
    x,y=center(a);u,v=center(b)
    return all({'left':x<u,'right':x>u,'above':y<v,'below':y>v}[w] for w in d.split('_'))
def direction(a,b):
    x,y=center(a);u,v=center(b)
    return ('left' if x<u else 'right')+'_'+('above' if y<v else 'below')
class Need(Exception):pass
def single(seq,txt):
    if len(seq)!=1:raise Need(f'{txt}需要唯一参照，当前有 {len(seq)} 个候选，无法唯一确定。')
    return seq[0]
def extreme(seq,m):
    if not seq:raise Need('方位筛选后没有可用于比较的候选。')
    if m=='unique':return single(seq,name(seq[0]['category']))
    return (min if m in ('top','leftmost') else max)(seq,key=lambda o:center(o)[int(m in ('top','bottom'))])
def attr(o,key):
    v=o['attributes'].get(key)
    if v is None:raise Need(f'{ident(o)} 号{name(o["category"])}缺少 `{key}`，无法完成该项比较。')
    return v
def angle(o):return attr(o,'axis_orientation_deg')%180
def delta(a,b):return abs((angle(a)-angle(b)+90)%180-90)
def area(o):return attr(o,'area_px2')
def mask(o):
    with np.load(attr(o,'mask_path'),allow_pickle=False) as f:return f['mask'].astype(bool)
def summary(obs):
    return '、'.join(f'{n} '+{'airplane':'架','ship':'艘','vehicle':'辆','bridge':'座','windmill':'台'}.get(c,'个')+name(c) for c,n in Counter(o['category'] for o in obs).items()) or '0 个候选'
def review(k,obs,L,ans,reference):
    notes=[]
    def group(c):
        key=lambda s:re.sub('[-_ ]','',s.lower())
        seq=[o for o in obs if key(o['category'])==key(c)]
        if not seq:raise Need(f'最终候选中没有{name(c)}，缺少题目所需的位置或测量依据。')
        return seq
    def brief():return ''.join(notes)
    def value(v,why):
        key=next(iter(ans))
        if isinstance(v,float):v=round(v,2)
        expected=ans[key]
        text=scalar({key:v})
        ok=v==expected
        reason=''
        if not ok:
            reason=why
            if type(v) in (int,float) and type(expected) in (int,float):
                diff=abs(v-expected)
                reason+=f'与参考值相比，结果{"多" if v>expected else "少"} {diff:.2f}。'
        return ('相符' if ok else '不相符',brief()+f'复核结果为 **{text}**。',reason)
    def targets(seq,why,ordered=False):
        B=boxes(ans);A=[o['bbox'] for o in seq]
        pairs=match(A,B)
        hit=sum(v>=.5 for _,_,v in pairs)
        order=all(i==j for i,j,v in pairs)
        ok=hit==len(B)==len(A) and (order or not ordered)
        text=brief()+(f'复核选出 **{ids(seq)}**。' if seq else '筛选后没有匹配的候选。')
        if pairs:text+='对应框 IoU 为 '+ '、'.join(f'{v:.3f}' for i,j,v in pairs)+'。'
        if ok:return '相符',text,''
        if hit==len(B)==len(A) and not order:return '不相符',text,'水平框对应相同目标，但实测中心距离的排序与题目要求的参考顺序不一致。'
        miss=[b for b in B if max([iou(b,o['bbox']) for o in obs if not seq or o['category']==seq[0]['category']]+[0])<.5]
        if miss:
            why=f'定位取证未覆盖参考框 `{boxtext(miss[0])}`'+(' 等 '+str(len(miss))+' 个目标' if len(miss)>1 else '')+'（同类候选与该框的 IoU 均低于 0.50，可能为漏检、错类或框偏移）。'
        return '不相符',text,why+f'本轮选出 {len(seq)} 个框，参考为 {len(B)} 个，其中 {hit} 个匹配。'
    def ranked(c,rc,mode,rel,rank,n,ordered=False):
        arr=group(c);refs=group(rc)
        a=extreme(refs,mode)
        pool=[o for o in arr if o!=a and (not rel or where(o,a,rel))]
        notes.append(f'参照为 {ident(a)} 号{name(rc)}，'+(dirs[rel] if rel else '其余候选中')+f'有 {len(pool)} 个{name(c)}。')
        if rank:
            pool=sorted(pool,key=lambda o:dist(a,o),reverse=rank=='farthest')[:n]
            if pool:notes.append('所选中心距'+('依次' if len(pool)>1 else '')+'为 '+'、'.join(f'{dist(a,o):.2f}' for o in pool)+' 像素。')
        why=f'按 {ident(a)} 号的中心（{a["center"][0]:.1f}，{a["center"][1]:.1f}）筛选后，候选集合与参考不一致。'
        if k.startswith('center-'):
            truth=[o for o in reference if o['id']==L.get('reference_id')]
            if truth and truth[0]['category']==rc and iou(a['bbox'],truth[0]['bbox'])<.5:
                why=f'本轮用 {ident(a)} 号作为方位参照，其框与题库参照位置重合度不足，导致后续筛选范围改变。'
            elif rank and len(pool)>=n:
                why=f'本轮在{dirs[rel]}按中心距离选出{("最远" if rank=="farthest" else "最近")}的 {n} 个候选。参考目标虽有对应框，但部分未通过本轮方位或距离筛选。'
        return targets(pool,why,ordered)
    try:
        if k.startswith('center-'):
            return ranked(L['target_category'],L['reference_category'],L['reference_mode'],L['direction'],L.get('rank'),L.get('top_k'))
        rankmap={
        'SR03':('expresswayservicearea','overpass','unique','right_above',None,None),
        'SR13':('vehicle','basketballcourt','unique',None,'nearest',1),
        'SR19':('storagetank','storagetank','rightmost','left_above','farthest',1),
        'SR21':('airplane','airplane','bottom','right_above','nearest',1),
        'SR23':('tenniscourt','basketballcourt','unique','left_below','farthest',2,True),
        'SR25':('windmill','windmill','leftmost','right_above','nearest',2,True),
        'SR27':('vehicle','ship','rightmost','above','nearest',2,True)}
        if k in rankmap:return ranked(*rankmap[k])
        if k in ('SR35','SR15','SR12','SR42','SR20','SR02','C34','C07','C40'):
            c={'SR35':'airplane','SR15':'ship','SR12':'baseballfield','SR42':'baseballfield','SR20':'storagetank','SR02':'storagetank','C34':'storagetank','C07':'vehicle','C40':'baseballfield'}[k]
            arr=group(c)
            if k in ('SR12','SR20'):
                a=extreme(group('groundtrackfield'),'unique') if k=='SR12' else extreme(arr,'rightmost')
                arr=[o for o in arr if where(o,a,'left_above' if k=='SR12' else 'left_below')]
                notes.append(f'以 {ident(a)} 号为参照，方位筛选后剩 {len(arr)} 个候选。')
            if not arr:raise Need('没有满足方位条件的候选，无法进行面积比较。')
            sort=sorted(arr,key=area)
            big,small=sort[-1],sort[0]
            notes.append('掩码面积'+('从大到小' if len(arr)>1 else '')+'为 '+'、'.join(f'{ident(o)} 号 {area(o):,}' for o in sort[::-1][:6])+(' 等' if len(arr)>6 else '')+' 平方像素。')
            if k in ('SR35','SR15','SR12'):return targets([big],'按掩码排序面积最大的候选位置与参考目标不同。')
            if k=='C07':return value(attr(big,'color'),'最大掩码绑定的车辆颜色与题库不一致。')
            if k in ('SR42','SR02') and len(arr)<2:raise Need('只取得一个候选，缺少另一端的中心坐标。')
            if k=='SR02':return value(direction(big,small),'根据掩码选出的两个对象，其水平框中心方向与参考不同。')
            if k=='C40':
                l=extreme(arr,'leftmost');r=extreme(arr,'rightmost')
                if l!=extreme(arr,'bottom') or l==r:raise Need('无法唯一确定左下方与最右侧的两个棒球场。')
                return value(area(l)-area(r),'两处球场的分割面积差与参考掩码不一致。')
            if k=='SR42':a,b=big,small
            if k=='SR20':b=big
            if k=='C34':a,b=small,min(group('vehicle'),key=lambda o:dist(o,small))
            notes.append(f'取 {ids([a,b])} 的框中心，像素距离为 {dist(a,b):.3f}。')
            return value(dist(a,b)*(.5 if k=='C34' else 1),'掩码选出的对象及其定位框决定了测距端点。本轮两个中心的实测距离与参考不同。')

        if k=='SR18':
            a=extreme(group('vehicle'),'bottom')
            ok=[o for o in group('basketballcourt') if where(o,a,'right_above')]
            notes.append(f'以 {ident(a)} 号车辆为参照，右上方篮球场为 {ids(ok)}。')
            return value(len(ok),'本轮最下方车辆和篮球场的相对位置给出的候选数不同。')
        if k=='SR32':
            top=extreme(group('bridge')+group('dam'),'top')
            notes.append(f'{ident(top)} 号的中心纵坐标最小。')
            return value(top['category'],'上方对象的检测类别与题库不同。')
        if k in ('SR14','SR16','SR17','SR24','SR28','C28'):
            if k=='SR14':a=extreme(group('tenniscourt'),'rightmost')
            if k=='SR16':a=extreme(group('ship'),'rightmost')
            if k=='SR17':a=extreme(group('basketballcourt'),'unique')
            if k=='SR28':a=extreme(group('ship'),'rightmost')
            if k=='C28':a=extreme(group('bridge'),'unique')
            if k=='SR24':
                b=extreme(group('basketballcourt'),'unique')
                below=[o for o in group('tenniscourt') if where(o,b,'left_below')]
                if not below:raise Need('篮球场左下方未取得网球场参照。')
                a=min(below,key=lambda o:dist(o,b))
            pool=group('ship' if k=='SR16' else 'tenniscourt' if k=='SR24' else 'vehicle')
            pool=[o for o in pool if o!=a and (k!='SR24' or where(o,b,'above')) and (k!='SR28' or where(o,a,'below'))]
            ok=[o for o in pool if (delta(o,a)>=80 if k=='C28' else delta(o,a)<=10)]
            notes.append(f'参照 {ident(a)} 号的长轴为 {angle(a):.2f}°，符合方位与角度要求的候选为 {ids(ok)}。')
            why='第一个参照框与各候选的无向长轴夹角筛选得到了不同的目标集合。'
            if k in ('SR24','SR28'):return value(len(ok),why)
            return targets(ok,why)
        if k in ('SR38','C30'):
            pool=group('vehicle' if k=='SR38' else 'airplane')
            ok=[o for o in pool if min(angle(o),180-angle(o))<=10 and (k!='SR38' or attr(o,'axis_length_px')/attr(o,'minor_axis_length_px')>=1.5)]
            notes.append(('按车辆长宽比至少 1.5、' if k=='SR38' else '按')+f'偏离水平不超过 10° 筛选，符合条件的候选为 {ids(ok)}。')
            return value(len(ok),'旋转框候选经过水平角度筛选后数量与参考不同。')
        if k in ('SR09','SR29','SR30','SR31','SR40','SR41','C38','C41'):
            if k=='SR09':
                d=extreme(group('dam'),'unique')
                a,b=[single([o for o in group(c) if where(o,d,'right_below')],name(c)) for c in ['bridge','river_corridor']]
                m1,m2=mask(a),mask(b);common=int((m1&m2).sum())
                notes.append(f'两区域交集有 {common} 个前景像素。')
                return value(0<common<min(area(a),area(b)),'两个实测掩码的交集与参考拓扑关系不同。')
            if k=='C41':
                a,b=[extreme(group(c),'unique') for c in ('overpass','road_surface')]
                notes.append(f'取 {ids([a,b])} 两个掩码的交集。')
                return value(int((mask(a)&mask(b)).sum()),'道路和立交桥分割轮廓的交集与参考不同。')
            vehicles=group('vehicle')
            if k in ('SR29','SR30','SR31'):
                areas=group('expresswayservicearea');bottom=extreme(areas,'bottom')
                if len(areas)<2:raise Need('只取得一个服务区，无法区分上、下两个服务区。')
                region=extreme(areas,'top') if k=='SR29' else bottom
            else:region=extreme(group('road_surface' if k=='SR41' else 'bridge'),'unique')
            rr=mask(region)
            ok=[]
            for o in vehicles:
                x,y=map(int,center(o)); inside=bool(rr[y,x])
                if k=='SR31':valid=inside
                else:
                    cover=int((mask(o)&rr).sum())/area(o)
                    valid=cover==1 if k=='SR29' else cover==0 if k=='SR30' else inside and cover>=.5
                if valid:ok.append(o)
            notes.append(f'以 {ident(region)} 号的真实掩码核对 {len(vehicles)} 个车辆候选，符合条件的有 {len(ok)} 个（{ids(ok)}）。')
            why='按定位框与区域掩码核算的车辆归属和参考不同。'
            if k in ('SR29','SR30'):
                if not ok:raise Need('没有符合题目要求的车辆可用于排序。')
                return targets([min(ok,key=lambda o:dist(o,bottom)) if k=='SR29' else max(ok,key=area)],why)
            return value(100*len(ok)/len(vehicles) if k=='C38' else len(ok),why)
        if k in ('C31','C32'):
            pairs=list(itertools.combinations(group('windmill' if k=='C31' else 'vehicle'),2))
            if not pairs:raise Need('没有取得两个独立候选，不能成对测距。')
            a,b=(max if k=='C31' else min)(pairs,key=lambda pair:dist(*pair))
            notes.append(f'共比较 {len(pairs)} 对中心，{ids([a,b])} 相距 {dist(a,b):.2f} 像素。')
            if k=='C31':return value(dist(a,b),'最远端点的定位框中点给出的实测距离偏离参考值。')
            return targets([a,b],'按本轮位置选出的最近车辆对与参考不一致。')
        if k in ('C35','C36','C37','C45'):
            if k in ('C35','C45'):
                tanks=group('storagetank');balls=group('baseballfield') if k=='C35' else []
                notes.append(f'保留 {len(tanks)} 个储罐候选'+(f'和 {len(balls)} 个棒球场候选' if k=='C35' else '')+'。')
                return value(len(tanks)-len(balls),'检测得到的类别数量与题库不一致，原始候选均计入。')
            a=group('vehicle')
            if k=='C37':
                nr=sum(center(o)[0]>=400 for o in a)
                notes.append(f'右半区有 {nr} 个车辆中心，全部车辆候选共 {len(a)} 个。')
                return value(100*nr/len(a),'本轮右半区车辆数与总数的比例偏离参考值。')
            q=Counter(('upper_' if center(o)[1]<400 else 'lower_')+('left' if center(o)[0]<400 else 'right') for o in a)
            notes.append('按中心点划分，'+'、'.join(dirs[s]+str(q[s]) for s in ('upper_left','upper_right','lower_left','lower_right'))+'。')
            return value(single([s for s in q if q[s]==max(q.values())],'最多的象限'),'本轮中心点分布给出的最大象限与参考不同。')
        if k=='C49':
            courts=group('tenniscourt')
            horizontal=[o for o in courts if min(angle(o),180-angle(o))<=10]
            if not horizontal:raise Need('未检出符合水平容差的上排候选。')
            threshold=max(center(o)[1] for o in courts)-3
            a=extreme(horizontal,'leftmost');b=extreme([o for o in courts if center(o)[1]>=threshold],'rightmost')
            notes.append(f'{ids([a,b])} 的无向夹角为 {delta(a,b):.2f}°。')
            return value(delta(a,b)>=80,'按本轮候选的轴向夹角判断，与参考关系不同。')
        if k in ('C06','C09','C46','C47'):
            def clr(o):return str(attr(o,'color')).strip().lower().replace(' ','_').replace('grey','gray')
            vehicles=group('vehicle');color='dark_gray' if k=='C09' else 'red'
            ref=single([o for o in vehicles if clr(o)==color],('深灰色' if k=='C09' else '红色')+'车辆')
            pool=[o for o in vehicles if clr(o)=='white'] if k=='C09' else group('airplane')
            if not pool:raise Need('没有明确的白色车辆候选。')
            other=extreme(pool,'rightmost') if k=='C47' else min(pool,key=lambda o:dist(ref,o))
            notes.append(f'以 {ident(ref)} 号车为参照，选出 {ident(other)} 号，中心距 {dist(ref,other):.2f} 像素。')
            why='颜色筛选与中心位置计算得到的目标和参考不一致。'
            if k=='C46':return value(dist(ref,other)*.5<=60,why)
            if k=='C47':return value(direction(other,ref),why)
            return targets([other],why)
        descriptions={
        'SR33':'每艘船是否真实停靠在指定码头','SR37':'船与各码头之间唯一的实际停靠归属',
        'SR36':'连续停车排的完整成员及每个成员的实测掩码','SR43':'连续停泊排的完整成员及每个成员的实测掩码',
        'C01':'近机身的翼根部件是否为红色','C02':'机翼有无红色标记','C05':'机头的有向朝向及深灰色参照机','C08':'皮卡车型和敞开货斗',
        'C10':'罐顶是否以白色为主','C11':'各储罐顶部的颜色与对应的实例掩码','C12':'蓝灰色和白色罐顶的部位颜色',
        'C13':'网球场与篮球场各自的场地配色','C14':'内场是否为绿色与对应的整场掩码','C15':'船只的红色顶棚','C16':'近矩形船身及首尾是否平直',
        'C17':'卡车独立驾驶室和白色长方形货厢','C18':'深灰色罐顶及大块浅色区域是否存在',
        'C19':'飞机机头是否朝上','C20':'飞机机头是否朝左','C21':'船头是否朝右','C22':'船头是否水平朝右','C23':'卡车类别及驾驶室的有向朝向','C24':'船头方向能否区分正反',
        'C29':'卡车子类及其与立交桥的旋转框长轴','C33':'橙红色篮球场的场地配色','C42':'球场内棕色裸土子区域的独立掩码','C43':'完整车位的逐个边界与占用状态','C44':'两侧机动车道的逐条定位和归属','C48':'白色罐顶与各实例的实测面积','C50':'绿色内场自身的形状'}
        if k in descriptions:
            extra=''
            if k in ('C19','C20','C21','C22','C23','C24','C05'):extra='无向长轴无法区分首尾。'
            if k in ('C10','C11','C12','C14','C15','C18','C01','C02','C48'):extra='物体主体颜色不能替代指定部位的标记。'
            if k in ('SR37','SR33'):extra='相邻或靠近不能确定停靠归属。'
            if k in ('C29','C17','C23','C08'):extra+='当前车辆类别合并为 vehicle，不能单凭车辆框确认车型。'
            raise Need('仅凭本轮对象字段无法确认'+descriptions[k]+'。'+extra)
        raise ValueError('unknown case '+k)
    except Need as e:
        return '证据不足',brief()+'未能据此唯一复核题目所需结果。',str(e)

