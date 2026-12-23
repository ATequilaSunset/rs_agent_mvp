import fs from 'node:fs'
import assert from 'node:assert/strict'
import z from 'node:zlib'
import {createHash} from 'node:crypto'
const md=fs.readFileSync('report.md','utf8')
const read=f=>JSON.parse(fs.readFileSync(f))
const summary=read('summary.json'), hashes=read('selection.json').images
const views=fs.readdirSync('action_views').filter(s=>s.endsWith('.png'))
const sections=md.split('\n## ').slice(1)
assert.equal(sections.length,12)
for(const f of views){
 assert(md.includes('action_views/'+f))
 const b=fs.readFileSync('action_views/'+f)
 const chunks=[]
 let i=8
 while(i<b.length){
  let n=b.readUInt32BE(i),type=b.toString('ascii',i+4,i+8)
  assert.equal(z.crc32(b.subarray(i+4,i+8+n)),b.readUInt32BE(i+8+n))
  if(type=='IDAT')chunks.push(b.subarray(i+8,i+8+n))
  i+=n+12
 }
 const pixels=z.inflateSync(Buffer.concat(chunks))
 assert(pixels.length>b.readUInt32BE(16)*b.readUInt32BE(20)*2)
}
for(const [,file] of md.matchAll(/(?:href="|src="|\]\()([^"#)]+\.\w+)/g))assert(fs.existsSync(file),file)
for(const r of fs.readFileSync('inputs/inputs.jsonl','utf8').trim().split('\n').map(JSON.parse)){
 const k=r.sample_id.slice(-5)
 let seg=sections.find(x=>x.startsWith(k+'\n'))
 let entry=summary.cases.find(x=>x.id==k)
 assert(seg.includes(r.question)&&seg.includes('**中文**')&&seg.includes(entry.zh)&&seg.includes('src="inputs/'+r.image+'"')&&seg.includes('src="action_views/'+k+'.png"'))
 assert.equal(createHash('sha256').update(fs.readFileSync('inputs/'+r.image)).digest('hex'),hashes[r.image])
 assert(seg.includes(entry.reference)&&seg.includes(entry.result))
 if(entry.verdict!='相符'){
   assert(seg.includes('错误原因概述')&&seg.includes('未进入下游')&&seg.includes(entry.cause))
   assert.equal(entry.actions.length,entry.steps.length)
   for(const step of entry.steps)assert(seg.includes(step))
 }
}
console.log(views.length,'PNGs, 12 originals, review sections and links verified.')
