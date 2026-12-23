const fs=require('fs'),dir='action_views', k=process.argv[2], r=+process.argv[3]
const json=p=>JSON.parse(fs.readFileSync(p)),url=p=>'data:image/'+(p.endsWith('.jpg')?'jpeg':'png')+';base64,'+fs.readFileSync(p).toString('base64')
const navy='#0b192f',gold='#ffd45a',purple='#cfacff',mint='#8effc8',blue='#9cdcfe',silver='#c6d2e6'
const safe=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
function plot(k,r){
const objects=json(k+'/'+(r?'round_'+String(r).padStart(2,'0')+'.json':fs.existsSync(k+'/extraction_results.json')?'extraction_results.json':'extraction_results.partial.json')).objects
let s='<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="800" height="856" font-family="Noto Sans CJK SC" font-weight="bold"><rect width="800" height="856" fill="'+navy+'"/>'
function txt(x,y,v,c,size=17,anchor='start'){s+='<text x="'+x+'" y="'+y+'" fill="'+c+'" font-size="'+size+'" text-anchor="'+anchor+'">'+v+'</text>'}
function rect(x,y,w,h,c,l='none',b=0,a=0){s+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'" stroke="'+l+'" stroke-width="'+b+'" rx="'+a+'"/>'}
function line(p,c,b=2,closed=false,dash=0){for(const [color,width] of [[navy,b+1.7],[c,b]])s+='<polyline points="'+p.concat(closed?[p[0]]:[]).map(t=>t.join(',')).join(' ')+'" stroke="'+color+'" stroke-width="'+width+'" fill="none" stroke-linejoin="round" '+(dash?'stroke-dasharray="8 5"':'')+'/>'}
function tag(x,y,v,w,c,h=27){rect(x-w/2,y-h/2,w,h,c,navy,1,4);txt(x,y+h*.23,v,navy,h*.64,'middle')}
function img(p){return '<image width="800" height="800" xlink:href="'+url(p)+'"/>'}
txt(16,35,k+(r?'  R'+r:''),'#ffffff',k.length>6?16:20)
const cn=json('scripts/categories.json')
const cats=[...new Set(json(k+'/status.json').requirements.map(r=>r.category))]
const palette=[gold,purple,mint,blue,'#ffa2be','#ffb263']
let offset=k.length>6?201:146
const labels=cats.map((c,i)=>[palette[i%6],cn[c]||c])
if(objects.some(o=>!cats.includes(o.category)))labels.push([silver,'其他候选'])
if(objects.some(o=>o.attributes.obb_corners))labels.push(['#fff','虚线为长轴'])
if(objects.some(o=>o.attributes.mask_path))labels.push(['#fff','掩码面积 px²'])
if(!objects.length)labels.push(['#fff','无已保存候选'])
for(let [c,t] of labels){let width=Array.from(t).reduce((v,q)=>v+(q.charCodeAt(0)<256?10:17),0);if(offset+width>770)break;rect(offset,22,12,12,c,'none',0,2);txt(offset+19,35,safe(t),c);offset+=width+45}
s+='<g transform="translate(0 56)">'+img(k+'/'+json(k+'/input.json').image)
if(['C36','C37','C17'].includes(k))line([[400,0],[400,800]],mint,2.2,false,1)
if(['C36','C17'].includes(k))line([[0,400],[800,400]],mint,2.2,false,1)
const tags=[]
function overlap(a,b){return Math.max(0,Math.min(a[2],b[2])-Math.max(a[0],b[0]))*Math.max(0,Math.min(a[3],b[3])-Math.max(a[1],b[1]))}
for(const [i,o] of objects.entries()){
let [x,y,X,Y]=o.bbox,[cx,cy]=o.center,n=o.id.replace(/^o0(?=\d\d$)/,''),a=o.attributes
let main=cats.includes(o.category),c=main?palette[cats.indexOf(o.category)%6]:silver
let v=n,w=36,h=26
if(!main||objects.length>16){w=29;h=21}
if(objects.length>35){h=16;w=23}
if(a.mask_path&&fs.existsSync(a.mask_path.replace('.npz','.png'))){
s+='<defs><mask id="m'+n+'" maskUnits="userSpaceOnUse" x="0" y="0" width="800" height="800">'+img(a.mask_path.replace('.npz','.png'))+'</mask></defs><rect width="800" height="800" fill="'+c+'" opacity="0.48" mask="url(#m'+n+')"/>'
if(objects.length<=19){v+='  '+a.area_px2.toLocaleString('en-US');w=102}
}
let desc=a.fuselage_color||a.color||a.shape||a.visible_condition
if(desc&&objects.length<=14&&typeof desc==='string'&&desc.length<=17){v+='  '+desc;w=16+v.length*10}
if(a.obb_corners){
const p=a.obb_corners, mid=(a,b)=>a.map((v,j)=>(v+b[j])/2),m=p.map((v,j)=>mid(v,p[(j+1)%4]))
line(p,c,2.3,true)
const len=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1])
line(len(m[0],m[2])>len(m[1],m[3])?[m[0],m[2]]:[m[1],m[3]],c,1.9,false,1)
if(a.axis_orientation_deg!=null&&objects.length<=9&&v===n){v+='  '+a.axis_orientation_deg.toFixed(1)+'°';w=105}
}else line([[x,y],[X,y],[X,Y],[x,Y]],c,main?2.3:1.6,true)
if(main)s+='<circle cx="'+cx+'" cy="'+cy+'" r="3.4" stroke="'+navy+'" fill="'+c+'" stroke-width="1.4"/>'
if(objects.length>45&&!main)continue
const tt=h/2+6,tw=w/2+7
let best=Infinity,chosen
for(let j=0;j<7;j++)for(const [u,t] of [[cx,y-tt],[cx,Y+tt],[x-tw,cy],[X+tw,cy],[cx,y+tt],[cx,Y-tt]]){
let tx=Math.min(796-w/2,Math.max(w/2+4,u)),ty=Math.min(796-h/2,Math.max(h/2+4,t+(t<cy?-1:1)*j*22))
let z=[tx-w/2-2,ty-h/2-2,tx+w/2+2,ty+h/2+2]
let score=tags.reduce((v,q)=>v+overlap(q.z,z)*200,0)+objects.reduce((v,q)=>v+overlap(q.bbox,z),0)+j*100
if(score<best){best=score;chosen={tx,ty,z,v,w,c,h,cx,cy,x,y,X,Y}}
}
tags.push(chosen)
}
for(const {tx,ty,v,w,c,h,cx,cy,x,y,X,Y} of tags){
const bx=Math.min(X,Math.max(tx,x)),by=Math.min(Y,Math.max(ty,y))
if(Math.abs(tx-bx)>w/2+9||Math.abs(ty-by)>h/2+10)line([[bx,by],[tx,ty]],c,1.5)
tag(tx,ty,safe(v),w,c,h)
}
s+='</g></svg>'
fs.writeFileSync(dir+"/"+k+(r?'_r'+r:'')+".svg",s)
}
plot(k,r)
