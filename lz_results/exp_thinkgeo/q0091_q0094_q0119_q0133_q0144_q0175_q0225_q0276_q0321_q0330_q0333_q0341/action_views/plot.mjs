// Run from the experiment folder. Compile render.c first with
// gcc action_views/render.c -l:librsvg-2.so.2 -l:libcairo.so.2 -o /tmp/thinkgeo12_render
// node action_views/plot.mjs
import fs from 'node:fs'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {execFileSync} from 'node:child_process'
const read=f=>JSON.parse(fs.readFileSync(f,'utf8'))
const rows=fs.readFileSync('inputs/inputs.jsonl','utf8').trim().split('\n').map(JSON.parse)
const cyan='#43efff',yellow='#ffd359',pink='#ff758e',mint='#86ffac',gray='#c4cce0',ink='#0a182d',white='#f7fafc'
import path from 'node:path'
const zh={airplane:'飞机',vehicle:'车辆',car:'汽车',truck:'卡车',red_truck:'红色卡车',basketballcourt:'篮球场',ship:'船只',harbor:'港口',parking_lot:'停车场',parkinglot:'停车场',house:'房屋',zebra_crossing:'斑马线',zebra_crossings:'斑马线',tenniscourt:'网球场',tennis_court:'网球场',expressway_service_area:'服务区',highway:'公路',main_highway:'主干道',road:'道路',bridge:'桥梁',runway_marking:'跑道标记',runway:'跑道',electrical_transmission_tower:'输电塔',transmission_tower:'输电塔',tower:'塔',windmill:'风车',airport:'机场',overpass:'立交桥',storagetank:'储罐',chimney:'烟囱',dam:'水坝',stadium:'体育场',baseballfield:'棒球场',groundtrackfield:'田径场',trainstation:'火车站',golffield:'高尔夫球场',expresswayservicearea:'服务区',expresswaytollstation:'收费站'}
const attrZh={white:'白',dark:'深色','dark blue':'深蓝','light blue':'浅蓝',red:'红',black:'黑',blue:'蓝',green:'绿',orange:'橙',gray:'灰',grey:'灰',silver:'银',yellow:'黄',parked:'停放',moving:'行驶',intact:'完好'}
const escapeText=t=>String(t).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
const nameOf=key=>zh[key]||key
const actionName=d=>d?.name||d?.arguments?.mode||d?.action||'invalid'
const toolName={hbb_detect:'HBB',obb_detect:'OBB',segment_objects:'掩码',vlm_perception:'定位',detect:'定位',attributes:'属性',finish:'结束',invalid:'未执行'}
function layerColor(k,o){
 if(o.tool=='obb_detect')return k=='q0175'&&o.category=='vehicle'?gray:yellow
 if(o.tool=='segment_objects')return '#ad97ff'
 if(o.tool=='vlm_perception')return mint
 if(o.category=='house')return pink
 if(o.category=='parkinglot'||o.category=='tenniscourt')return '#ffac51'
 if(['airplane','vehicle','ship','bridge'].includes(o.category)){
   if(k=='q0333'&&o.category=='ship'||k=='q0144'&&o.category=='airplane')return '#ffac51'
   return cyan
 }
 return gray
}
function legendOf(k,records){
 const groups=new Map()
 for(const o of records){
   const tag=toolName[o.tool]+' '+nameOf(o.category)
   if(!groups.has(tag))groups.set(tag,[layerColor(k,o),0])
   groups.get(tag)[1]++
 }
 return [...groups].map(([t,[c,n]])=>[c,t+' '+n])
}
const clamp=(x,lo,hi)=>Math.max(lo,Math.min(hi,x))
const rect=(x,y,w,h,c,r=0)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+c+'"/>'
const text=(x,y,t,c,size=22,anchor='start')=>'<text x="'+x+'" y="'+y+'" text-anchor="'+anchor+'" font-family="Noto Sans CJK SC, sans-serif" font-weight="bold" font-size="'+size+'" fill="'+c+'">'+t+'</text>'
const line=(x,y,X,Y,c,w,dash='')=>'<line x1="'+x+'" y1="'+y+'" x2="'+X+'" y2="'+Y+'" stroke="'+c+'" stroke-width="'+w+'" '+dash+'/>'
const length=(s,size)=>[...s].reduce((t,c)=>t+(c.charCodeAt(0)>255?1:c==' '?0.26:0.62)*size,0)
const cross=(a,b)=>Math.max(0,Math.min(a[2],b[2])-Math.max(a[0],b[0]))*Math.max(0,Math.min(a[3],b[3])-Math.max(a[1],b[1]))
function draw(k,row,records,legend,title,out,scale=0) {
 const {width:w,height:h}=row.image_size
 const W=1000,H=W*h/w,f=W/w
 let start=180, offset=0
 let bar=text(22,44,title,white,24)
 for(const [c,txt] of legend){
    let size=21
    const step=length(txt,size)+55
    if(start+step>1020){offset+=43;start=24}
    bar+=rect(start,29+offset,14,14,c,3)+text(start+24,44+offset,escapeText(txt),c,size)
    start+=step
 }
 const top=70+offset
 const pw=scale||Math.max(Math.min(w,2300),1400),ph=Math.ceil((H+top)*pw/W)
 let svg='<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="'+pw+'" height="'+ph+'" viewBox="0 0 1000 '+(top+H)+'" preserveAspectRatio="none">'
 svg+=rect(0,0,W,H+top,ink)+bar
 svg+='<g transform="translate(0 '+top+')"><image width="1000" height="'+H+'" preserveAspectRatio="none" xlink:href="inputs/'+row.image+'"/>'
 const marks=records.map(o=>{
   const b=o.bbox.map(n=>n*f),[l,t,r,bottom]=b
   const pts=o.obb_corners?.map(p=>p.map(n=>n*f))||[[l,t],[r,t],[r,bottom],[l,bottom]]
   const color=layerColor(k,o),muted=color==gray&&records.length>14
   let label=o.id.startsWith('o')?o.id.slice(1).replace(/^0(?=\d\d)/,''):o.id
   if(o.obb_corners&&!(k=="q0175"&&o.category=="vehicle"))label+='  '+o.axis_orientation_deg.toFixed(1)+'°'+(o.axis_orientation_ambiguous?' *':'')
   for(const v of Object.values(o.attrs||{})){
     if(v!==undefined)label+=' '+(v===null?'?':attrZh[v]||v)
   }
   return {o,b,pts,color,muted,label}
 }).sort((a,b)=>Number(b.muted)-Number(a.muted))
 for(const {o,b,pts,color,muted} of marks) {
   const sw=muted?1.5:marks.length>18?2.4:3.4
   if(o.mask_path)throw Error('mask overlay required '+o.mask_path)
   const shape='<polygon points="'+pts.map(p=>p.join(',')).join(' ')+'" fill="none" stroke-linejoin="round" '
   svg+='<g opacity="'+(muted?.7:1)+'">'+shape+'stroke="'+ink+'" stroke-width="'+(sw+2.4)+'"/>'+shape+'stroke="'+color+'" stroke-width="'+sw+'"/></g>'
   if(o.obb_corners){
     const x=(b[0]+b[2])/2,y=(b[1]+b[3])/2,theta=o.axis_orientation_deg*Math.PI/180
     const dx=Math.cos(theta)*o.axis_length_px*f/2,dy=Math.sin(theta)*o.axis_length_px*f/2
     for(const [c,sz] of [[ink,6],[yellow,3.4]])svg+=line(x-dx,y-dy,x+dx,y+dy,c,sz,'stroke-dasharray="11 7"')
   }
 }
 const labels=[]
 for(const {o,b:[l,t,r,bot],label,color,muted} of marks){
    if(muted)continue
    const size=marks.length>18?16:marks.length>9?18:21
    const dx=Math.ceil(length(label,size))+12,dy=size+9
    const mx=(l+r)/2,my=(t+bot)/2
    let best=null
    for(const gap of [4,16,35,60,92]){
      for(let [x,y] of [[mx-dx/2,t-dy-gap],[mx-dx/2,bot+gap],[r+gap,my-dy/2],[l-dx-gap,my-dy/2],[l,t-dy-gap],[r-dx,t-dy-gap],[r+gap,t-dy],[l-gap-dx,bot]]){
        x=clamp(x,2,W-dx-2);y=clamp(y,2,H-dy-2)
        const box=[x-2,y-2,x+dx+2,y+dy+2]
        const X=clamp(mx,x,x+dx),Y=clamp(my,y,y+dy)
        const X1=clamp(X,l,r),Y1=clamp(Y,t,bot)
        const distance=Math.hypot(X-X1,Y-Y1)
        const cost=labels.reduce((s,v)=>s+100*cross(v,box),0)+marks.reduce((s,v)=>s+(v.muted?0.01:2)*cross(v.b,box),0)+distance+.05*Math.hypot(mx-X,my-Y)
        if(!best||cost<best.cost)best={x,y,cost,box,X,Y,X1,Y1,distance}
      }
    }
    const {x,y,box,X,Y,X1,Y1,distance}=best
    labels.push(box)
    if(distance>8)svg+=line(X,Y,X1,Y1,ink,4)+line(X,Y,X1,Y1,color,2)
    svg+=rect(x-1,y-1,dx+2,dy+2,ink,5)+rect(x,y,dx,dy,color,4)+text(x+dx/2,y+size+1,escapeText(label),ink,size,'middle')
 }
 svg+='</g></svg>'
 const tmp='.local_'+k+'_'+process.pid+'.svg'
 fs.writeFileSync(tmp,svg,{flag:'wx'})
 try {execFileSync('/tmp/thinkgeo12_render',[String(pw),String(ph),out,tmp],{stdio:'inherit',timeout:30000})}
 finally {fs.unlinkSync(tmp)}
}
for(const row of rows) {
 const k=row.sample_id.slice(-5)
 if(process.argv[2]&&!process.argv.slice(2).includes(k))continue
 const dir=(rows.indexOf(row)<6?'run_001':'run_003')+'/samples/'+row.sample_id+'/upstream/'
 if(!fs.existsSync(dir+'status.json'))continue
 const sha=createHash('sha256').update(fs.readFileSync('inputs/'+row.image)).digest('hex')
 const status=read(dir+'status.json')
 const extraction=read(dir+'extraction_results'+(status.status=='completed'?'':'.partial')+'.json')
 const obj=extraction.objects
 assert.equal(extraction.image.sha256,sha)
 const rounds=read(dir+'trace.json').rounds
 const details=[],all=[],observations=Object.entries(extraction.observations).map(([id,v])=>{
   const p=path.relative(process.cwd(),v.path)
   assert(p.startsWith(dir))
   assert.equal(createHash('sha256').update(fs.readFileSync(p)).digest('hex'),v.sha256)
   const obs=read(p)
   assert.equal(obs.image_sha256,sha)
   return {id,obs,round:+p.match(/round_(\d+)/)[1]}
 })
 for(const r of rounds) {
   const d=r.decision
   const name=toolName[actionName(d)]||actionName(d)
   const batch=observations.filter(v=>v.round===r.round)
   if(!batch.length){
     if(k=='q0133'&&r.round==3&&r.error){
       const raw=JSON.parse(read(dir+'round_03/perception/generation/response.json').content).detections
       const valid=raw.filter(a=>a.bbox_1000.length===4)
       assert.equal(valid.length,12)
       assert(raw.slice(0,2).every(a=>a.category=='electrical_transmission_tower'&&!a.bbox_1000.length))
       const layer=valid.map((a,i)=>({id:'H'+(i+1),tool:'vlm_perception',category:a.category,
          bbox:a.bbox_1000.map((n,j)=>n*(j%2?row.image_size.height:row.image_size.width)/1000)}))
       details.push({round:3,layer,legend:[[pink,'房屋候选 12（整批未通过校验）'],[white,'输电塔坐标为空']],label:'第 3 轮  原始'})
     }else if(r.error && r.slot_consumed){
       let msg='动作未产生有效观测'
       if(r.error.includes('use attribute mode'))msg='车辆已检出，应查询颜色属性'
       if(r.error.includes('Undeclared detection category'))msg='未声明要检测的类别，校验未通过'
       if(r.error.includes('segmentation cannot start'))msg='没有房屋框，分割未启动'
       else if(r.error.includes('truncated'))msg='输出被截断，无有效结果'
       else if(r.error_stage==='decision_validation')msg='决策校验未通过'
       details.push({round:r.round,layer:[],legend:[[pink,msg]],label:'第 '+r.round+' 轮  '+name})
     }
     continue
   }
   const layer=[]
   for(const {id,obs} of batch){
     if(obs.object_id&&obs.bound_bbox){
       const o=obj.find(v=>v.id==obs.object_id)
       const matches=all.filter(m=>m.id==o.id)
       const m=matches.find(m=>m.bbox.every((n,i)=>n==obs.bound_bbox[i]))
       assert(m,'unmatched attributes '+o.id)
       m.attrs={...m.attrs,...obs.attributes}
       layer.push({...m,attrs:obs.attributes})
       continue
     }
     for(const a of obs.detections){
       const match=obj.filter(o=>o.measurements.some(m=>m.observation_id==id&&m.raw_source_id==a.source_id))
       assert(match.length<=1)
       const n=match[0]?.id||('R'+r.round+'-'+(layer.length+1))
       if(match.length)assert.deepEqual(a.bbox,match[0].measurements.find(m=>m.observation_id==id&&m.raw_source_id==a.source_id).bbox)
       if(obs.tool=='obb_detect')assert.equal(a.obb_corners.length,4)
       const m={...a,id:n,tool:obs.tool,attrs:{},round:r.round}
       layer.push(m);all.push(m)
     }
   }
   let legend=legendOf(k,layer)
   if(!layer.length)legend=[[white,k=='q0144'?'车辆补检  0 个结果':'未检出目标']]
   if(k=='q0144'&&r.round==2)legend=[['#ffac51','机身颜色  5 架均为白色']]
   const label='第 '+r.round+' 轮  '+name
   details.push({round:r.round,layer:structuredClone(layer),legend,label})
 }
 assert(obj.every(o=>all.some(m=>m.id==o.id)))
 const preview=process.env.PREVIEW==='1'
 const dest=preview?'/tmp/tg12_':'action_views/'
 let legend=legendOf(k,all)
 if(k=='q0133'&&all.every(m=>m.category=='vehicle'))legend.push([pink,'未取得有效输电塔或房屋框'])
 if(k=='q0144')legend.push([white,'标注为机身颜色'],[pink,'车辆 0'])
 if(!all.length)legend=[[white,'未得到有效检测框']]
 if(all.some(m=>m.obb_corners))legend.push([white,'虚线为长轴'])
 if(all.some(m=>m.axis_orientation_ambiguous))legend.push([white,'* 轴向有歧义'])
 if(all.some(m=>m.attrs.color))legend.push([white,'框号后为颜色'])
 draw(k,row,all,legend,k,dest+k+'.png',preview?630:0)
 if(!preview&&details.length>1)for(const {round,layer,legend,label} of details){
    draw(k,row,layer,legend,label,dest+k+'_r'+round+'.png')
 }
 console.log(k,all.length,details.map(d=>d.label+' × '+d.layer.length))
}
