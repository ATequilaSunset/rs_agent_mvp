'use strict';
const data = JSON.parse(document.getElementById('data').textContent);
if(data.subset) document.querySelector('h1').textContent =
  data.execution==='replay_run_001' ? '小样本审核 · 历史响应回放' : '小样本审核';
const $ = id => document.getElementById(id);
const txt = (id,s) => {$(id).textContent=s};
const esc = x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const labels=['正确','错误','存疑','无法判定'];
const rows=data.rows, byID=new Map(rows.map(x=>[x.sid,x]));
const storeKey='phase1_'+data.uid;
let notes={}, view=[], selected='',localOK=true;
try {notes=JSON.parse(localStorage.getItem(storeKey)||'{}')}catch {localOK=false}
const current=()=>byID.get(selected);
const noteOf=id=>notes[id]||{mark:'',cause:'',note:''};
const badge=r=>'<span class="badge '+r.style+'">'+esc(r.grade)+'</span>';
const compact=r=>r.sid.replace('dior-center-','C · ').replace('dior-spatial-','P · ').replace('thinkgeo_','T · ');
const html=(id,s)=>{$(id).innerHTML=s};
const stat=(label,value,subtitle)=>'<div class="stat"><span class="num teal">'+esc(value)+'</span><b>'+esc(label)+'</b><div class="mini">'+esc(subtitle)+'</div></div>';
function stats(){
 const reviewed=rows.filter(r=>noteOf(r.sid).mark);
 const n=reviewed.length, unresolved=rows.filter(r=>r.tier==='manual'&&!noteOf(r.sid).mark).length;
 html('stats',data.stats.map(m=>stat(...m)).join('')+stat('人工审核',n+' / '+rows.length,data.running?'正在推理，刷新后查看新记录':'无自动评分且未审核 '+unresolved+' 题'));
 txt('notice',localOK?'':'本地存储不可用，请导出 JSON');
}
function matches(r){
 const verdict=$('verdict').value, mark=noteOf(r.sid).mark, filter=$('marked').value;
 const v={manual:r.tier==='manual',draft:r.tier==='draft',right:r.correct===true,wrong:r.correct===false,miss:r.status!=='answered',overflow:r.status==='context_overflow'||r.status==='context_error'};
 const query=$('search').value.trim().toLowerCase();
 const issue=$('issue').value;
 if(issue&&!({blocked:r.rawMatch===true&&r.correct===false,direction:r.reversedEdges>0,
   length:r.runInfo.calls.some(c=>c.finish_reason==='length'),type:r.mismatch,review:r.initialMatch===false})[issue])return false;
 return (!$('kind').value||r.kind===$('kind').value)&&(!$('source').value||r.source===$('source').value)&&(!verdict||v[verdict])&&
 (!filter||(filter==='none'?!mark:filter===mark))&&
 [r.sid,r.question,r.zh,r.image_id,r.kind].join(' ').toLowerCase().includes(query)
}
function list(scroll=true){
 html('list',view.map(r=>{
   let mark=noteOf(r.sid).mark;
   return '<button class="item '+(r.sid===selected?'active':'')+'" data-id="'+esc(r.sid)+'"><div class="spread"><b>'+esc(compact(r))+'</b>'+badge(r)+'</div>'+
   '<div class="clip">'+esc(r.zh||r.question)+'</div><div class="mini">'+esc(mark?'已审 · '+mark:r.statusCN)+'</div></button>';
 }).join(''));
 txt('hits',view.length+' / '+rows.length+' 题');
 if(scroll){
   const a=$('list').querySelector('.active');
   if(a){
    const offset=a.getBoundingClientRect().top-$('list').getBoundingClientRect().top;
    if(offset<0||offset+a.offsetHeight>$('list').clientHeight)$('list').scrollTop+=offset-15;
   }
 }
}
function filter(preferred){
 view=rows.filter(matches);
 selected=view.find(r=>r.sid===preferred)?.sid || view[0]?.sid || '';
 render();
}
function move(d){
 const r=view[view.findIndex(x=>x.sid===selected)+d];
 if(r){selected=r.sid;render()}
}
function draw(){
 let r=current(); if(!r || !$('viewport').clientWidth)return;
 const w=r.width,h=r.height,scale=Number($('zoom').value)/100;
 const factor=Math.min($('viewport').clientWidth/w,$('viewport').clientHeight/h)*scale;
 $('stage').style.width=w*factor+'px';$('stage').style.height=h*factor+'px';
 txt('scale',Math.round(scale*100)+'%');
 const svg=$('marks');svg.setAttribute('viewBox','0 0 '+w+' '+h);svg.replaceChildren();
 const nodes=Object.fromEntries(r.nodes.map(n=>[n.id,n]));
 function element(type,attrs,val){
  const part=document.createElementNS('http://www.w3.org/2000/svg',type);
  Object.entries(attrs).forEach(([k,v])=>part.setAttribute(k,v));
  if(val)part.textContent=val;
  svg.append(part);
 }
 function box(coords,color,name,style){
  if(!coords||coords.length!==4)return;
  const [x,y,x2,y2]=coords, u=1/factor;
  const a={x,y,width:x2-x,height:y2-y,fill:'none','stroke-width':(style==='all'?1:2.6)*u,stroke:color};
  if(style==='ref')a['stroke-dasharray']=(6*u)+' '+(4*u);
  if(style!=='all')element('rect',{...a,stroke:'#001526','stroke-width':4*u,opacity:.65});
  element('rect',a);
  if($('ids').checked){
   const size=style==='all'?10:12;
   if(style!=='all'&&(x2-x)*factor<70)name=name.split(' ')[0];
   const ty=style==='ref'?y2+14*u:y-4*u;
   element('text',{x:Math.max(1,Math.min(w-8*name.length*u,x)),y:Math.min(h-3*u,Math.max(13*u,ty)),
    'font-family':'system-ui','font-size':size*u,'font-weight':700,fill:color,stroke:'#001222',
    'stroke-width':3.5*u,'paint-order':'stroke','stroke-linejoin':'round'},name);
  }
 }
 if($('all').checked)r.nodes.forEach(n=>box(n.bbox,'#e1e8ea',n.id,'all'));
 if($('land').checked)r.landmarks.forEach((id,i)=>box(nodes[id]?.bbox,'#d4a6ff','R'+(i+1)+' '+id,'land'));
 if($('pred').checked)r.predIds.forEach((id,i)=>box(nodes[id]?.bbox,'#3be6ff','P'+(i+1)+' '+id,'pred'));
 if($('raw').checked)r.rejected.forEach((id,i)=>box(nodes[id]?.bbox,'#ff74a6','X'+(i+1)+' '+id,'pred'));
 if($('ref').checked)r.goldBoxes.forEach((coords,i)=>box(coords,'#ffaf45','G'+(i+1),'ref'));
}
function reviewControls(){
 const a=noteOf(selected);
 $('cause').value=a.cause||'';$('note').value=a.note||'';
 document.querySelectorAll('#marksManual button').forEach(b=>b.classList.toggle('chosen',b.textContent===a.mark));
 txt('saved',a.mark?'已标记 · '+a.mark:a.note||a.cause?'已记录备注':'未审核');
}
function persist(){
 try{localStorage.setItem(storeKey,JSON.stringify(notes));localOK=true}catch{localOK=false}
 stats();
}
function saveReview(mark=noteOf(selected).mark){
 if(!selected)return;
 notes[selected]={mark,cause:$('cause').value,note:$('note').value};
 persist();txt('saved',localOK?'已暂存':'请导出 JSON');
}
function render(){
 list();$('empty').hidden=!!selected;$('sample').hidden=!selected;
 const r=current(); if(!r)return;
 const idx=view.indexOf(r);
 $('prev').disabled=idx<=0;$('next').disabled=idx>=view.length-1;
 txt('pos',(idx+1)+' / '+view.length);
 html('meta','<b>'+esc(r.sid)+'</b>'+badge(r)+'<span class="mini">'+esc(r.kind)+'　/　'+esc(r.routeCN)+'</span>');
 txt('question',r.question);txt('translation',r.zh||'');
 $('orig').href=r.photo;$('photo').src=r.photo;$('photo').alt=r.sid+' 原图';
 $('card').hidden=!r.card;if(r.card)$('card').href=r.card;else $('card').removeAttribute('href');
 $('rawLabel').style.display=r.rejected.length?'inline-flex':'none';
 $('zoom').value=100;$('viewport').scrollTo(0,0);draw();requestAnimationFrame(draw);
 const label='<div class="spread"><h3>模型输出</h3><span class="badge">'+esc(r.statusCN)+'</span></div>';
 html('compare',label+'<div class="result">'+esc(r.prediction)+'</div>'+
  (r.rejected.length?'<p class="soft">被拦截候选（粉色 X）　'+esc(r.rejected.join('、'))+'</p>':'')+
  '<div class="soft why">'+esc(r.reason||'')+'</div><div style="border-top:1px solid var(--line);padding-top:9px;margin-top:10px"><b>'+
   esc(r.refTitle)+'</b></div><div class="result why">'+esc(r.refText)+'</div>'+
   (r.initialNote?'<div class="att"><b>助手初核 · 待人工确认</b><br>'+esc(r.initialNote)+'</div>':'')+
   (r.advice&&!r.initialNote?'<div class="att">'+esc(r.advice)+'</div>':''));
 const show=(title,o)=>'<details><summary>'+title+'</summary><pre>'+esc(typeof o==='string'?o:JSON.stringify(o,null,2))+'</pre></details>';
 html('details','<h3>推理记录</h3><div class="soft">'+esc(r.stats)+'</div>'+
  (r.landmarks.length?'<div class="cell">参照物 '+esc(r.landmarks.join('、'))+'</div>':'')+
  show('证据与校验反馈',r.evidence)+show('模型最终答复',r.final||'无最终答复')+show('节点与测量',r.nodes)+
  show('参考信息',r.reference)+show('运行信息',r.runInfo));
 reviewControls();
}
function download(name,type,content){
 const url=URL.createObjectURL(new Blob([content],{type}));
 const anchor=document.createElement('a');anchor.href=url;anchor.download=name;anchor.click();
 setTimeout(()=>URL.revokeObjectURL(url),2000);
}
function cell(v){
 let s=String(v??'');if(/^\s*[=+@-]/.test(s))s="'"+s;
 return '"'+s.replaceAll('"','""')+'"';
}
$('csv').onclick=()=>{
 const table=[['题号','数据集','题型','问题','中文辅助','推理状态','模型输出','参考','比对','人工判定','问题归因','备注']];
 rows.forEach(r=>{let a=noteOf(r.sid);table.push([r.sid,r.source,r.kind,r.question,r.zh,r.statusCN,r.prediction,r.refText,r.grade,a.mark,a.cause,a.note])});
 download('Qwen4_人工审核.csv','text/csv;charset=utf-8','\ufeff'+table.map(row=>row.map(cell).join(',')).join('\r\n'));
};
$('json').onclick=()=>download('Qwen4_审核记录.json','application/json',JSON.stringify({uid:data.uid,notes},null,2));
$('import').onchange=async function(){
 const file=this.files[0];if(!file)return;
 try{
  const d=JSON.parse(await file.text());
  if(d.uid!==data.uid||!d.notes||typeof d.notes!=='object')throw Error();
  for(const [id,val] of Object.entries(d.notes)){
   if(!byID.has(id)||!['',...labels].includes(val.mark)||typeof val.cause!=='string'||typeof val.note!=='string')throw Error();
  }
  if(Object.keys(notes).length&&!confirm('使用导入文件中的记录覆盖相同题目的本地审核记录？'))return;
  Object.assign(notes,d.notes);persist();filter(selected);txt('notice','已导入 '+Object.keys(d.notes).length+' 条记录');
 }catch{alert('无法导入，请选择本次实验导出的审核 JSON。')}finally{this.value=''}
};
$('list').onclick=e=>{const b=e.target.closest('[data-id]');if(b){selected=b.dataset.id;render()}};
$('prev').onclick=()=>move(-1);$('next').onclick=()=>move(1);
$('fit').onclick=()=>{$('zoom').value=100;draw();$('viewport').scrollTo(0,0)};
['pred','raw','ref','land','all','ids','zoom'].forEach(n=>$(n).oninput=draw);
$('marksManual').onclick=e=>{if(e.target.tagName==='BUTTON'){
 const label=e.target.textContent; saveReview(label===noteOf(selected).mark?'':label);reviewControls();list(false);
}};
$('cause').onchange=()=>saveReview();$('note').oninput=()=>saveReview();
$('saveNext').onclick=()=>{saveReview();const idx=view.findIndex(r=>r.sid===selected);const next=view.slice(idx+1).find(matches);filter(next?.sid||selected)};
$('clear').onclick=()=>{['source','verdict','marked','issue','kind','search'].forEach(n=>$(n).value='');filter(selected)};
['source','verdict','marked','issue','kind','search'].forEach(n=>$(n).oninput=()=>filter(selected));
document.onkeydown=e=>{if(['INPUT','TEXTAREA','SELECT'].includes(e.target.tagName)||e.ctrlKey||e.metaKey||e.altKey)return;
 if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();move(e.key==='ArrowLeft'?-1:1)}
};
html('rules',data.rules.map(r=>'<li>'+esc(r)+'</li>').join(''));
for(const k of new Set(rows.map(r=>r.kind)))$('kind').add(new Option(k,k));
new ResizeObserver(draw).observe($('viewport'));
stats();filter(location.hash.slice(1));
window.addEventListener('hashchange',()=>{if(byID.has(location.hash.slice(1)))filter(location.hash.slice(1))});
