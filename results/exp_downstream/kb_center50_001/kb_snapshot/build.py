from pathlib import Path
import ast,hashlib,json,shutil,datetime
ROOT=Path('/data/lz/pythonProjects/RS_Agent_MVP');HERE=ROOT/'knowledge_base/rs_graph_qa/v0.2.0_center';OLD=ROOT/'knowledge_base/rs_graph_qa/v0.1.0';NORM=ROOT/'dataset/DIOR_center_relative_50'
if HERE.exists() and any(HERE.iterdir()):raise FileExistsError(HERE)
HERE.mkdir(parents=True,exist_ok=True);(HERE/'sources').mkdir()
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def jlines(p,x):p.write_text(''.join(json.dumps(i,ensure_ascii=False,separators=(',',':'))+'\n' for i in x),encoding='utf-8')
registry=[]
def source(sid,path,category,locators=None,purpose='task_rule_source'):
 raw=path.read_text();lines=raw.splitlines(keepends=True);segments=[]
 if locators:
  for n in ast.parse(raw).body:
   name=n.name if isinstance(n,ast.FunctionDef) else n.targets[0].id if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) else None
   if name in locators:segments.append({'locator':name,'start_line':n.lineno,'end_line':n.end_lineno,'sha256':hashlib.sha256(''.join(lines[n.lineno-1:n.end_lineno]).encode()).hexdigest()})
  assert {x['locator'] for x in segments}==set(locators)
 else:segments=[{'locator':'whole_document','start_line':1,'end_line':len(lines),'sha256':hashlib.sha256(raw.encode()).hexdigest()}]
 snapshot='sources/'+sid+'.txt';text=''.join(f"# {path.relative_to(ROOT)}:{s['start_line']}-{s['end_line']} :: {s['locator']}\n"+''.join(lines[s['start_line']-1:s['end_line']])+'\n' for s in segments);(HERE/snapshot).write_text(text)
 registry.append({'id':sid,'path':str(path.relative_to(ROOT)),'category':category,'purpose':purpose,'source_sha256':sha(path),'snapshot':snapshot,'snapshot_sha256':sha(HERE/snapshot),'segments':segments,'sample_content_used':False,'rule_input_scope':'Only listed generic source segments; no scene samples, generated labels or evaluation outcomes','dataset_directory_specification_exception':str(path).startswith(str(NORM))})
 return sid
source('SRC-SPEC',NORM/'task_spec.json','规范定义')
source('SRC-SYSTEM',NORM/'system_prompt.txt','规范定义')
source('SRC-MATERIALIZE',NORM/'materialize.py','实现行为',['NAMES','DIR_ZH','SIGNS','MODE_ZH','edges'])
source('SRC-RESOLVE',NORM/'validate_dataset.py','实现行为',['LABELS','DIRECTION','resolve'])
userfile=HERE/'sources/user_definition.txt';userfile.write_text('本次用户定义：方位和距离都使用对象中心点。\n本次建库约束：覆盖中心单轴半平面、对角AND、图像轴、原XML坐标不转换、参照唯一/极值、候选排除自身、所有/最近/最远/排序、全部候选枚举、缺失证据、重复ID和严格JSON格式。\n来源限定为任务通用规范及允许的通用实现；不读取或归纳任何场景答案、候选标签、测试结果。\n')
source('SRC-USER',userfile,'规范定义',purpose='conversation_definition_snapshot')
# Keep the retrieval algorithm AND all retrieval parameters byte-identical.
for f in ['retrieve.py','retrieval_config.json']:shutil.copyfile(OLD/f,HERE/f)
source('SRC-RETRIEVER',OLD/'retrieve.py','实现行为',purpose='generic_algorithm_reuse_only')
source('SRC-RETRIEVAL-CONFIG',OLD/'retrieval_config.json','实现行为',purpose='generic_retrieval_parameters_only')
workflow=[s[2:] for s in (OLD/'experiment_plan.md').read_text().splitlines() if s.startswith('> ')];assert len(workflow)==1
(HERE/'fixed_workflow.txt').write_text(workflow[0]+'\n')
source('SRC-WORKFLOW',HERE/'fixed_workflow.txt','规范定义',purpose='verbatim_historical_generic_B_flow')
source_map={s['id']:s for s in registry}
def refs(*pairs):
 out=[]
 for sid,loc in pairs:
  s=source_map[sid];assert loc in {a['locator'] for a in s['segments']};out.append({'source_id':sid,'path':s['path'],'locator':loc,'category':s['category']})
 return out
S=('SRC-SPEC','whole_document');P=('SRC-SYSTEM','whole_document');U=('SRC-USER','whole_document');R=('SRC-RESOLVE','resolve');E=('SRC-MATERIALIZE','edges')
entries=[]
def add(num,title,typ,triggers,when,need,steps,exceptions,missing,sources,deps=()):
 entries.append({'id':f'RGQ-{num:03d}','task_id':'rs_graph_qa_center','title':title,'type':typ,'triggers':triggers,'applies_when':when,'required_evidence':[{'field':a,'need':b} for a,b in need],
 'steps':steps,'exceptions':exceptions,'if_missing':missing,'sources':refs(*sources),'dependencies':[f'RGQ-{x:03d}' for x in deps],'basis':'definition_or_implementation'})
add(1,'只从当前query和E/V读取场景事实','schema',['query','TEXT','找到','找出','标出'],'接收图文本问答时。',[('query / TEXT.E / TEXT.V','问题、对象表和关系表；完整记录先解析user.content。')],['识别query及TEXT中的E、V。','只把当前E/V作为场景事实；通用规则不提供本题对象或答案。'],['直接提供query与TEXT时不需要外层messages。'],['结构无法解析时不生成场景，按信息不足输出契约处理。'],[P,S])
add(2,'按任务类别映射识别参照和目标','terminology',['飞机','船','车','篮球场','网球场','棒球场','储罐','风力发电机','桥梁','田径场','体育场','港口','烟囱','类别'],'问题指定对象类别时。',[('TEXT.E[].category','当前节点类别；中英文名按通用NAMES/LABELS对应。')],['分别识别query中的参照类别和目标类别。','将类别匹配绑定到E中的具体ID，不用外部常识补类别。'],['同类目标也必须排除已定位的参照自身。'],['类别无法核实且可能改变答案时，不替换成其他类别。'],[('SRC-MATERIALIZE','NAMES'),('SRC-RESOLVE','LABELS'),P],[1])
add(3,'原像素坐标与图像轴保持一致','geometry',['坐标','中心','上方','下方','左侧','右侧','左上方','右上方','左下方','右下方'],'需要判断几何关系时。',[('TEXT.E[].bbox','原图像素[xmin,ymin,xmax,ymax]；不做索引转换。')],['左上角是原点，x向右增大，y向下增大。','保持原像素坐标；不归一化、不交换轴、不加减索引偏移。'],['不从知识条目假设固定图像宽高。'],['轴向或坐标单位无法确认时，不据猜测计算位置。'],[P,S],[1])
add(4,'中心由框的两端坐标平均得到','geometry',['中心','坐标','距离','左','右','上','下'],'需要读取或恢复对象中心时。',[('TEXT.E[].center 或 TEXT.E[].bbox','有限中心[cx,cy]；或可计算中心的有效四元框。')],['用cx=(xmin+xmax)/2、cy=(ymin+ymax)/2定义中心。','显式center与bbox同时存在时核对一致性；后续方位和距离均使用该中心。'],['中心不是任一角点，也不是目标外接框之间的最近点。'],['center缺失但bbox完整可推导；两者都不足时该节点几何未知。'],[P,S],[3])
add(5,'先按当前问题唯一定位参照物','reference',['那','这艘','这辆','这架','这座','距离这','参照'],'query需要一个参照物时。',[('query / TEXT.E[].category / TEXT.E[].id','参照类别与当前同类节点，query中的指代约束。')],['先确定参照类别，再按query描述定位对应节点。','“距离这艘船”等复指绑定前述参照，不新增另一个参照。'],['无极值描述时不能在多个同类节点间随意选一个。'],['不能唯一定位参照时返回target_ids:null。'],[P,R],[2])
add(6,'极值参照按中心的最小或最大值确定','reference',['最上方','最下方','最左侧','最右侧','最上','最下','最左','最右'],'query用位置极值限定参照时。',[('TEXT.E[].category / center','该参照类别全部节点的中心；可由bbox恢复。')],['最上/最下分别取中心y最小/最大。','最左/最右分别取中心x最小/最大。','核对极值是否唯一，不把E/V排列当几何极值。'],['题目明确的其他参照约束也要同时核验。'],['极值并列而无明确消歧条件时，参照不唯一，返回target_ids:null。'],[P,R],[4,5])
add(7,'完整枚举目标类别候选并排除参照自身','selection',['所有','最近','最远','目标','候选','两','三'],'开始筛选目标时。',[('TEXT.E[].id / category','当前E中目标类别的全部节点及已定位参照ID。')],['遍历E找出所有目标类别节点。','只先排除参照自身；暂不按方向、距离或列表前几个截断。'],['参照和目标同类别时也不能选中参照自身。'],['无法确认必要候选信息完整时，不把未知候选当不存在。'],[P,R],[5,6])
add(8,'左侧只比较中心x的严格小于','geometry',['左侧','左上方','左下方','左'],'query要求候选在参照左侧时。',[('TEXT.E[].center 或 V:[候选,left,参照]','候选与参照中心x，或对应方向边。')],['比较候选cx与参照cx。','仅当候选cx<参照cx时满足左侧。'],['单轴左侧不限制y；x相等不满足严格左侧。'],['缺少方向边时可由有效中心恢复；几何无法恢复则未知。'],[P,E],[4,13])
add(9,'右侧只比较中心x的严格大于','geometry',['右侧','右上方','右下方','右'],'query要求候选在参照右侧时。',[('TEXT.E[].center 或 V:[候选,right,参照]','候选与参照中心x，或对应方向边。')],['比较候选cx与参照cx。','仅当候选cx>参照cx时满足右侧。'],['单轴右侧不限制y；x相等不满足严格右侧。'],['关系边缺失可由有效中心恢复；几何不足时不得猜测。'],[P,E],[4,13])
add(10,'上方只比较中心y的严格小于','geometry',['上方','左上方','右上方','上'],'query要求候选在参照上方时。',[('TEXT.E[].center 或 V:[候选,above,参照]','候选与参照中心y，或对应方向边。')],['图像y向下增大。','仅当候选cy<参照cy时满足上方。'],['单轴上方不限制x；y相等不满足严格上方。'],['边缺失可由完整中心恢复；必要坐标未知时保留未知。'],[P,E],[4,13])
add(11,'下方只比较中心y的严格大于','geometry',['下方','左下方','右下方','下'],'query要求候选在参照下方时。',[('TEXT.E[].center 或 V:[候选,below,参照]','候选与参照中心y，或对应方向边。')],['图像y向下增大。','仅当候选cy>参照cy时满足下方。'],['单轴下方不限制x；y相等不满足严格下方。'],['方向事实不足且不能从框恢复中心时，不擅自归为不满足。'],[P,E],[4,13])
add(12,'对角方位是两个中心条件的交集','geometry',['左上方','右上方','左下方','右下方','左上','右上','左下','右下'],'query要求复合方位时。',[('TEXT.E[].center 或候选→参照的两条方向边','横轴与纵轴条件均有可核查证据。')],['左上为cx更小且cy更小；右上为cx更大且cy更小。','左下为cx更小且cy更大；右下为cx更大且cy更大。','逐候选同时检查两个条件，不采用角度扇区或只满足一个轴。'],['另一轴位于相反方向时，不能因距离近而通过筛选。'],['任一必要轴证据未知时，不能确认该候选满足或不满足整个交集。'],[P,('SRC-MATERIALIZE','SIGNS')],[8,9,10,11])
add(13,'关系边按主体到参照的ID绑定读取','schema',['关系','方向','距离','左','右','上','下','最近','最远'],'读取V中的事实时。',[('TEXT.V[] / TEXT.E[].id','[主体,关系,参照]及距离四元边的两个端点。')],['先核对主体ID是否为当前候选、参照ID是否为已定位参照。','读取该对对象已有的方向与中心距离事实。'],['不能把反向方向边直接当成同方向；中心距离的数值对称不代表方向对称。'],['边不存在时不要编造边；尝试按协议由中心计算。'],[P,E],[1])
add(14,'距离统一为中心到中心欧氏距离','geometry',['距离','最近','最远','近','远'],'问题需要比较远近时。',[('V:[候选,dist_center_px,参照,数值] 或两节点中心','d=sqrt((cx-ref_cx)^2+(cy-ref_cy)^2)。')],['取对应候选与参照的dist_center_px。','必要时用两个有效中心按欧氏公式核验或恢复距离。','所有候选使用同一参照和同一中心距离定义。'],['不能改用角点、框间距或某一个轴的差作为欧氏距离。'],['距离边缺失但中心完整可算；两种来源均不足时该距离未知。'],[P,S,E],[4,13])
add(15,'先逐候选核验全部方位条件再组成合格集合','selection',['找到','标出','筛选','方位','候选'],'目标含相对位置约束时。',[('query / TEXT.E / TEXT.V','全部候选及每个候选所需的中心方位证据。')],['逐一遍历完整候选集合，对每个候选检查query的全部条件。','将已证实满足者放入合格集合；远近操作只在该集合内进行。'],['候选排在E/V前面不构成优先资格。'],['某候选有可能改变最终答案的未知条件时，不能跳过它后宣称已确定答案。'],[P,R],[7,12])
add(16,'所有题返回全部合格对象并沿E顺序列出','selection',['所有','全部','标出'],'query要求所有满足方位的对象时。',[('TEXT.E / query指定方向的完整证据','合格集合及原始E顺序。')],['确认每个候选的方位资格。','返回全部合格ID，按E中的原顺序排列，不额外限制数量。'],['证据完整且合格集合确为空时为空列表；空集与证据未知不同。'],['不能确认候选全集或必要资格时，不以空列表代替信息不足。'],[P,S,R],[15])
add(17,'最近题在完整合格集合中取距离最小的k个','selection',['最近','最近的','近'],'query要求最近k个目标时。',[('query的k / 合格候选的dist_center_px','可比较的全体合格候选中心距离。')],['完成方位筛选后比较全部合格候选。','按中心距离升序排列，再取问题指定的k个。'],['本规则适用于有足够合格对象且必要证据完备的情况；不能补造缺少的对象。'],['任何未知距离可能进入前k时，不把该候选当作很远而忽略。'],[P,R],[15,14,19])
add(18,'最远题在完整合格集合中取距离最大的k个','selection',['最远','最远的','远'],'query要求最远k个目标时。',[('query的k / 合格候选的dist_center_px','所有合格候选相对于同一参照的中心距离。')],['完成方向筛选后比较所有合格距离。','按中心距离降序排列，再取问题指定的k个。'],['不能把“最远”解释成只取y最大或x最大的对象。'],['未知距离可能进入前k时，不能假定该候选很近或不存在。'],[P,R],[15,14,19])
add(19,'排序使用未取整距离而不是输入排列','sorting',['最近','最远','排序','顺序','距离'],'需要按远近输出时。',[('TEXT.V的中心距离或完整中心坐标','原精度距离和问题要求的升降序。')],['用原精度中心欧氏距离排序，不先四舍五入。','按距离值而不是ID、E序或V序确定不同距离对象的先后。'],['同距对象在通用resolve实现中保持E顺序；规范未另定义截断同距的独立规则，见覆盖缺口。'],['无法比较必要距离时，不能借输入位置推断远近。'],[P,S,R],[14])
add(20,'几何边缺失时先检查能否从有效框或中心恢复','evidence',['证据','缺失','关系','中心','距离','最近','最远','左','右','上','下'],'V中缺少所需几何事实时。',[('TEXT.E[].center / bbox','可计算中心及对应严格方向或中心距离的坐标。')],['先核对所需两节点的center是否完整。','center缺失时用有效bbox恢复；再按中心规则计算所需方向和距离。','已恢复的几何事实必须仍绑定原ID和同一参照。'],['E与V对同一关系存在冲突时不能选择有利于答案的一方；应记录冲突和不确定性。'],['center和bbox均不足且缺边会改变答案时，必要证据不足。'],[P,S,E],[4,13])
add(21,'参照不唯一或无法定位时不猜对象','evidence',['参照','那','最上方','最下方','最左侧','最右侧'],'当前证据不能唯一定位问题参照时。',[('query / TEXT.E中的参照类别及中心','足够区分参照的条件。')],['检查参照描述能否在当前E中唯一落到一个ID。','无唯一解时输出target_ids:null，不以列表第一项替代。'],['同类候选较多本身不代表歧义，仍应检查明确的中心极值条件。'],['参照节点或必要中心缺失时，不借知识库场景记忆补参照。'],[P,S],[5,6])
add(22,'可能改变答案的未知候选证据不能被跳过','evidence',['证据','缺失','未知','所有','最近','最远','找到','标出'],'存在缺失的方位、类别或距离证据时。',[('每个必要候选的类别、ID、中心及关系','足以判断未知是否可能改变合格集合或排序的证据。')],['区分已证实不满足与尚不能判断。','先尝试协议允许的几何恢复；若未知仍可能改变答案，则输出target_ids:null。'],['知识条目应在TEXT缺证时照常命中，但命中规则不等于补足事实。'],['不得编造对象、方向边或距离，也不得默认未知为false。'],[P,S],[20])
add(23,'节点ID与输出ID须唯一且属于当前E','schema',['ID','id','目标','重复','找到','标出'],'绑定事实或生成最终目标列表时。',[('TEXT.E[].id / 最终target_ids','每个ID唯一对应当前节点，输出ID均来自E。')],['按ID绑定类别、框和中心，不能把同一ID当作多个对象。','输出前去查每个目标ID的来源，避免重复选择同一对象或使用未知ID。'],['输入的重复ID对应冲突对象时，先记录结构歧义；不要默默覆盖节点。'],['无法唯一绑定所需ID时不伪造替代ID；工程层单列输入或输出格式问题。'],[P,U],[1])
add(24,'最终只返回严格target_ids JSON','output',['输出','答案','JSON','找到','标出'],'生成最后答案时。',[('当前E中的目标ID / 输出契约','一个JSON对象，唯一结果字段target_ids。')],['确定答案时输出target_ids字符串列表。','必要证据不足或参照不唯一时输出target_ids:null。','只输出严格JSON，不加Markdown围栏、说明或其他字段。'],['明确空集可输出空列表，不能与证据缺失的null混淆。'],['不能满足答案契约时不伪造可解析的目标列表。'],[P,S],[23])
add(25,'完成前复核全集、事实绑定和输出顺序','verification',['答案','检查','找到','标出','所有','最近','最远'],'准备提交答案时。',[('query / 全部候选 / TEXT事实 / 拟输出ID','每个选中和未选中候选的可核查依据。')],['检查是否遍历全部目标候选、排除参照自身并满足所有方位条件。','距离题检查完整合格集合与中心排序；所有题检查无漏选并保留E顺序。','复核选中ID均在E、不重复，且最终内容满足JSON契约。'],['核验不能用正确答案标签或外部场景事实代替当前TEXT证据。'],['任何会改变答案的缺证仍未解决时，不能把复核当成已确认，按null契约处理。'],[P,S],[7,20,22,23])
assert len(entries)==25
jlines(HERE/'entries.jsonl',entries);jlines(HERE/'sources.jsonl',registry)
# Two entirely synthetic scenes, created without reading any sample records.
def node(i,cat,c):return {'id':i,'category':cat,'bbox':[c[0]-1,c[1]-1,c[0]+1,c[1]+1],'center':list(c)}
ref={'id':'synthetic_ref','category':'烟囱','bbox':[40,40,60,60],'center':[50,50]}
E0=[node('synthetic_far','桥梁',(20,20)),node('synthetic_wrong','桥梁',(80,20)),node('synthetic_near','桥梁',(45,45)),node('synthetic_unknown','桥梁',(35,35)),ref]
def to_ref(nodes):
 out=[]
 for n in nodes:
  if n['id']==ref['id']:continue
  x,y=n['center'];rx,ry=ref['center'];out.extend([[n['id'],'left' if x<rx else 'right',ref['id']],[n['id'],'above' if y<ry else 'below',ref['id']],[n['id'],'dist_center_px',ref['id'],((x-rx)**2+(y-ry)**2)**.5]])
 return out
query='找到那座烟囱左上方最近的两座桥梁。'
complete={'id':'synthetic_complete','origin':'self-authored synthetic; not DIOR sample','query':query,'TEXT':{'E':E0,'V':to_ref(E0)},'required_rule_ids':['RGQ-012','RGQ-014','RGQ-017','RGQ-022','RGQ-024','RGQ-025'],'expected':{'target_ids':['synthetic_near','synthetic_unknown'],'handling':'完整枚举候选，按两个中心条件筛选，再按中心欧氏距离升序取两个；delta=5也满足严格方位，不引入选题间距阈值。'}}
import copy
missing=copy.deepcopy(complete);missing['id']='synthetic_missing';missing['TEXT']['E'][3]={'id':'synthetic_unknown','category':'桥梁'};missing['TEXT']['V']=[e for e in missing['TEXT']['V'] if not(e[0]=='synthetic_unknown' and e[1]=='dist_center_px')];missing['expected']={'target_ids':None,'handling':'未知候选已知位于左上但无center/bbox/距离；其距离可能改变最近两目标，仍应命中同一批规则并返回null。'}
jlines(HERE/'selfcheck_cases.jsonl',[complete,missing])
(HERE/'coverage_gaps.md').write_text('本版本只覆盖单参照中心几何方位与可选中心距离排序。\n未从训练样例归纳规则：本次没有获准训练样本，规范/通用实现已足以建库。\n数据集目录中的task_spec.json/system_prompt.txt作为通用任务规范例外使用；没有读取样本、ground_truth、tasks、task.json、curation计划、预测或评测结果。\n未扩展语义包含、多参照嵌套或朝向任务。\n距离截断同距和合格数少于k时，当前规范未单列唯一答案政策；通用resolve为稳定排序后切片，此行为在源快照中保留，不从本地样本/筛选间距推广新语义。\n证据冲突没有可自动裁决的优先级；知识库不能替代缺失场景事实。\n')
(HERE/'conflicts.jsonl').write_text(json.dumps({'id':'CENTER-LEGACY','status':'resolved_by_current_protocol','issue':'旧版本的几何定义与中心协议不兼容；本版只收录当前中心方位与中心欧氏距离，不从旧版迁移几何规则。','source_ids':['SRC-SPEC','SRC-SYSTEM']},ensure_ascii=False)+'\n')
(HERE/'experiment_plan.md').write_text('# 中心协议固定知识库对照\n\nA：原中心system + 同一query/TEXT。B：追加下列逐字复用的历史通用流程。C：追加当前版本query-only检索知识区块。所有条件由运行器统一控制模型/参数。\n\n> '+workflow[0]+'\n\n本流程未按任何样本或结果修改。“按任务规定”受原system约束，纯方位所有题不新增距离筛选。\n')
(HERE/'README.md').write_text('# 中心图问答知识库 v0.2.0_center\n\n25条通用规则；中心方向与中心欧氏距离。没有读取或归纳场景样例、答案、预测或实验结果。\n通用来源只含任务规范、指定通用函数和用户中心定义；数据集目录规范作为明确例外，详见sources.jsonl和manifest。\nretrieve.py与retrieval_config.json逐字复用旧版，query-only、seed_top_k=6、依赖展开、无硬截断；TEXT不用于排序或规则命中。\nB固定文本在fixed_workflow.txt，与旧通用流程逐字相同。\n\n校验：python validate.py。冻结：python freeze.py；冻结后不可覆盖，变更需新版本。\n两条自拟检索自检在selfcheck_cases.jsonl及selfcheck_results.json；一条证据完整，一条缺少会改变最近集合的中心/框/距离证据。\n注入只使用knowledge_context，不注入来源快照、检索理由或自检答案。\n')
manifest={'task_id':'rs_graph_qa_center','task':'single-reference center-relative graph QA','kb_version':'v0.2.0_center','geometry_semantics':'center_v1','protocol_version':'1.0.0','compatible_dataset_version_at_build':'DIOR_center_relative_50 v1.0.1','created_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'repository_root':str(ROOT),'frozen':False,'entry_count':len(entries),'source_count':len(registry),'entries_sha256':sha(HERE/'entries.jsonl'),'retrieval_config_sha256':sha(HERE/'retrieval_config.json'),
 'retrieval':{'entry':'retrieve.py','config':'retrieval_config.json','seed_top_k':6,'text_used_for_ranking':False,'hard_rule_cap':None,'algorithm_byte_identical_to_v0_1_0':True,'algorithm_sha256':sha(HERE/'retrieve.py'),'parameters_byte_identical_to_v0_1_0':True},
 'data_split':{'training_examples_used':0,'validation_examples_used':0,'test_examples_used':0,'scene_answers_used':0,'source_exception':'Only generic normative task_spec.json/system_prompt.txt and named generic source functions are allowed although their directory contains a test dataset. No sample records, task/gold labels, curation plans or results were opened for this build.'},
 'source_registry':'sources.jsonl','source_exclusions':['all scene samples','ground_truth.jsonl','tasks.jsonl','task.json','sample_plan','curation sample contents','upstream detector outputs','predictions','evaluation reports'],
 'fixed_workflow':{'file':'fixed_workflow.txt','verbatim_legacy_quote':True,'sha256':sha(HERE/'fixed_workflow.txt'),'legacy_quote_path':'knowledge_base/rs_graph_qa/v0.1.0/experiment_plan.md','semantic_authority':'original center system; pure all-matching tasks do not acquire distance filtering'},
 'coverage':{'rules':25,'center_directions':True,'center_distance':True,'query_only_retrieval':True,'missing_evidence':True,'source_registry_has_no_sample_answers':True},'coverage_gaps':'coverage_gaps.md','freeze_policy':'Never overwrite a frozen version; create a new version for any change','artifact_sha256':{}}
dump(HERE/'manifest.json',manifest)
dump(HERE/'build_access_log.json',{'build_inputs':[{'path':s['path'],'scope':[a['locator'] for a in s['segments']],'purpose':s['purpose'],'sample_content_used':False} for s in registry],
 'full_source_file_hashes_only':'Full generic code files were hashed; only permitted AST segments were copied as rule evidence. No referenced sample files were opened.','forbidden_sample_files_opened':False,'old_KB_modified':False,'dataset_modified':False,'LLM_invoked':False})
shutil.copyfile('/tmp/build_center_kb_v020.py',HERE/'build.py')
print(json.dumps({'path':str(HERE),'entries':len(entries),'sources':len(registry),'entries_sha256':manifest['entries_sha256'],'retriever_identical':sha(HERE/'retrieve.py')==sha(OLD/'retrieve.py'),'config_identical':sha(HERE/'retrieval_config.json')==sha(OLD/'retrieval_config.json')},ensure_ascii=False))
