// Run from the experiment folder. Compile render.c first with
// gcc action_views/render.c -l:librsvg-2.so.2 -l:libcairo.so.2 -o /tmp/thinkgeo_rsvg_report
// node action_views/plot.mjs
import fs from 'node:fs'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {execFileSync} from 'node:child_process'
const read=f=>JSON.parse(fs.readFileSync(f,'utf8'))
const rows=fs.readFileSync('inputs/inputs.jsonl','utf8').trim().split('\n').map(JSON.parse)
const cyan='#43efff',yellow='#ffd359',pink='#ff758e',mint='#86ffac',gray='#c4cce0',ink='#0a182d',white='#f7fafc'
const zh={airplane:'飞机',vehicle:'车辆',basketballcourt:'篮球场',ship:'船只',harbor:'港口',parking_spot:'停机位',swimming_pool:'泳池',house:'房屋',zebra_crossing:'斑马线'}
const col={white:'白',dark:'深色','dark blue':'深蓝','light blue':'浅蓝',red:'红'}
const header={
 q0057:[[yellow,'OBB  飞机 5'],[white,'虚线为长轴，* 表示轴向有歧义']],
 q0083:[[cyan,'HBB  车辆 13'],[yellow,'篮球场 2'],[pink,'颜色识别  红车 1']],
 q0090:[[mint,'模型定位  斑马线 2']],
 q0189:[[cyan,'HBB  车辆 4'],[gray,'港口 17']],
 q0196:[[cyan,'HBB  车辆 7'],[gray,'船只 9、港口 3'],[mint,'补检  房屋 1']],
 q0208:[[cyan,'HBB  船只 11'],[white,'补检  飞机 0'],[pink,'OBB  飞机候选 2']],
 q0218:[[cyan,'HBB  车辆 3'],[mint,'补检  泳池 1']],
 q0335:[[cyan,'HBB  飞机 4'],[mint,'定位  停机位 17'],[yellow,'状态  17 个均为 intact']],
 q0388:[[cyan,'HBB  飞机 14'],[white,'未定位航站楼']],
 q0417:[[cyan,'HBB  船只 2'],[gray,'飞机 1']]
}
const clamp=(x,lo,hi)=>Math.max(lo,Math.min(hi,x))
const rect=(x,y,w,h,c,r=0)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+c+'"/>'
const text=(x,y,t,c,size=22,anchor='start')=>'<text x="'+x+'" y="'+y+'" text-anchor="'+anchor+'" font-family="Noto Sans CJK SC, sans-serif" font-weight="bold" font-size="'+size+'" fill="'+c+'">'+t+'</text>'
const line=(x,y,X,Y,c,w,dash='')=>'<line x1="'+x+'" y1="'+y+'" x2="'+X+'" y2="'+Y+'" stroke="'+c+'" stroke-width="'+w+'" '+dash+'/>'
const length=(s,size)=>[...s].reduce((t,c)=>t+(c.charCodeAt(0)>255?1:c==' '?0.26:0.62)*size,0)
const cross=(a,b)=>Math.max(0,Math.min(a[2],b[2])-Math.max(a[0],b[0]))*Math.max(0,Math.min(a[3],b[3])-Math.max(a[1],b[1]))
function layerColor(k,o) {
 if(o.tool=='obb_detect')return k=='q0057'?yellow:pink
 if(o.tool=='vlm_perception')return mint
 if(o.category=='harbor'||k=='q0196'&&o.category=='ship'||k=='q0417'&&o.category=='airplane')return gray
 if(o.category=='basketballcourt')return yellow
 if(o.attributes.color=='red')return pink
 return cyan
}
function draw(k,row,records,legend,title,out,scale=0) {
 const {width:w,height:h}=row.image_size
 const W=1000,H=W*h/w, top=72, f=W/w
 const pw=scale||Math.max(w,1400),ph=Math.ceil((H+top)*pw/W)
 let svg='<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="'+pw+'" height="'+ph+'" viewBox="0 0 1000 '+(top+H)+'" preserveAspectRatio="none">'
 svg+=rect(0,0,W,H+top,ink)+text(24,45,title,white,25)
 let start=190
 for(const [c,txt] of legend){
    svg+=rect(start,29,14,14,c,3)+text(start+24,44,txt,c,22)
    start+=length(txt,22)+60
 }
 assert(start<1045,title+' legend overflow '+start)
 svg+='<g transform="translate(0 '+top+')"><image width="1000" height="'+H+'" preserveAspectRatio="none" xlink:href="inputs/'+row.image+'"/>'
 const marks=records.map(o=>{
   const b=o.bbox.map(n=>n*f),[l,t,r,bottom]=b
   const pts=o.obb_corners?.map(p=>p.map(n=>n*f))||[[l,t],[r,t],[r,bottom],[l,bottom]]
   const color=layerColor(k,o), muted=color==gray
   let label=o.id.slice(2)
   if(o.attributes.color)label+=' '+col[o.attributes.color]
   if(k=='q0057')label+='  '+o.axis_orientation_deg.toFixed(1)+'°'+(o.axis_orientation_ambiguous?' *':'')
   if(k=='q0208'&&o.obb_corners)label+='  '+o.confidence.toFixed(3)
   return {o,b,pts,color,muted,label}
 }).sort((a,b)=>Number(b.muted)-Number(a.muted))
 for(const {o,b,pts,color,muted} of marks) {
   const sw=muted?1.8:k=='q0057'?5:k=='q0189'?2.4:3.4
   const shape='<polygon points="'+pts.map(p=>p.join(',')).join(' ')+'" fill="none" stroke-linejoin="round" '
   svg+='<g opacity="'+(muted?.68:1)+'">'+shape+'stroke="'+ink+'" stroke-width="'+(sw+2.4)+'"/>'+shape+'stroke="'+color+'" stroke-width="'+sw+'"/></g>'
   if(k=='q0057'){
     const x=(b[0]+b[2])/2,y=(b[1]+b[3])/2,theta=o.axis_orientation_deg*Math.PI/180
     const dx=Math.cos(theta)*o.axis_length_px*f/2,dy=Math.sin(theta)*o.axis_length_px*f/2
     for(const [c,sz] of [[ink,6],[yellow,3.4]])svg+=line(x-dx,y-dy,x+dx,y+dy,c,sz,'stroke-dasharray="11 7"')
   }
 }
 const labels=[]
 for(const {o,b:[l,t,r,bot],label,color,muted} of marks){
    if(muted)continue
    const size=k=='q0057'?32:k=='q0189'?17:k=='q0335'?18:20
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
    svg+=rect(x-1,y-1,dx+2,dy+2,ink,5)+rect(x,y,dx,dy,color,4)+text(x+dx/2,y+size+1,label,ink,size,'middle')
 }
 svg+='</g></svg>'
 const tmp='.local_'+k+'_'+process.pid+'.svg'
 fs.writeFileSync(tmp,svg,{flag:'wx'})
 try {execFileSync('/tmp/thinkgeo_rsvg_report',[String(pw),String(ph),out,tmp],{stdio:'inherit',timeout:30000})}
 finally {fs.unlinkSync(tmp)}
}
for(const row of rows) {
 const k=row.sample_id.slice(-5)
 if(process.argv[2]&&!process.argv.slice(2).includes(k)) continue
 const dir='run_001/samples/'+row.sample_id+'/upstream/'
 const file=fs.readFileSync('inputs/'+row.image)
 const sha=createHash('sha256').update(file).digest('hex')
 const status=read(dir+'status.json')
 const obj=read(dir+'extraction_results'+(status.status=='completed'?'':'.partial')+'.json').objects
 const rounds=read(dir+'trace.json').rounds.filter(r=>r.decision.action!='finish')
 const all=[],details=[]
 for(const {round,decision:d} of rounds){
   const u=dir+'round_'+String(round).padStart(2,'0')+'/'
   const attrs=d.arguments.mode=='attributes'
   let layer=[]
   if(attrs){
     for(const id of d.arguments.object_ids){
       const a=read(u+'perception/'+id+'/observation.json')
       const mark=all.find(v=>v.id==id)
       assert.equal(a.image_sha256,sha);assert.equal(a.object_id,id);assert.deepEqual(a.bound_bbox,mark.bbox)
       mark.attributes=a.attributes
       layer.push(mark)
     }
   }else{
     const obs=read(u+(d.action=='perceive'?'perception/':'')+'observation.json')
     assert.equal(obs.image_sha256,sha)
     for(const a of obs.detections) {
       const match=obj.filter(o=>o.measurements.some(m=>m.tool==obs.tool&&m.raw_source_id==a.source_id&&m.bbox.every((v,i)=>v===a.bbox[i])))
       assert.equal(match.length,1)
       if(obs.tool=='obb_detect')assert.equal(a.obb_corners.length,4)
       const mark={...a,id:match[0].id,tool:obs.tool,attributes:{}}
       layer.push(mark);all.push(mark)
     }
   }
   const key=d.name||d.arguments.mode
   const legend=key=='attributes'?(k=='q0335'?[[mint,'停机位 17'],[yellow,'17 个均为 intact（完好）']]:[[cyan,'车辆颜色 13'],[pink,'标红 1']]):
     key=='detect'&&!layer.length?[[white,'模型补检飞机  0 个结果']]:
     [...new Set(layer.map(o=>o.category))].map(cat=>[layerColor(k,layer.find(o=>o.category==cat)),zh[cat]+' '+layer.filter(o=>o.category==cat).length])
   const name=({detect:'定位',hbb_detect:'HBB',obb_detect:'OBB',attributes:'属性'})[key]
   details.push({round,layer:structuredClone(layer),legend,name})
 }
 assert.equal(all.length,obj.length)
 assert.equal(new Set(all.map(x=>x.id)).size,obj.length)
 if(k=='q0335')assert.equal(all.filter(o=>o.attributes.visible_condition=='intact').length,17)
 if(k=='q0083')assert.equal(all.filter(o=>o.attributes.color=='red').length,1)
 const preview=process.env.PREVIEW==='1'
 const dest=preview?'/tmp/thinkgeo_preview_':'action_views/'
 draw(k,row,all,header[k],k,dest+k+'.png',preview?650:0)
 if(!preview&&details.length>1)for(const {round,layer,legend,name} of details){
   draw(k,row,layer,legend,'第 '+round+' 轮  '+name,dest+k+'_r'+round+'.png')
 }
 console.log(k,all.length,details.map(d=>d.name+' '+d.layer.length))
}
