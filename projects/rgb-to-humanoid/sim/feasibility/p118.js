import {read,visuals,createRig,loadSKU} from './rig.js?v=41'
const el=id=>document.getElementById(id)
const item={id:'beef-profile',geometry:'profile',diameter_mm:66.04,height_mm:36.83,mask:{heightFraction:.6}}
const names={dex1:'Dex1',dex3:'Dex3',brainco:'BrainCo'}
const [{tests,chosen},checks]=await Promise.all([read('canonical/can-results.json'),read('canonical/can-checks.json'),loadSKU(item)])
const rig=createRig({stage:el('stage'),wire:el('wire'),mask:{checked:false}},document.querySelector('canvas'))
rig.orbit.addEventListener('change',rig.render)
el('reset').onclick=()=>{rig.reset();rig.render()}
el('wire').onchange=()=>{rig.wire();rig.render()}
const pairs=a=>a.filter((_,i)=>i%2===0).map((row,i)=>[row,a[i*2+1]])
const count=a=>pairs(a).filter(pair=>pair.every(x=>x.at(-1).reason==='held')).length
const runs=(h,newFit)=>tests.filter(r=>r[0]===h&&Array.isArray(r[1])===newFit)
let hand='brainco',newFit=true,trial=0,frames,active,token=0,timer
const seek=el('seek'),play=el('play')
function pause(){clearInterval(timer);timer=null;play.textContent='Play'}
function draw(){
 const i=+seek.value
 rig.pose(frames[i]);rig.render()
 el('time').textContent=((i===38?1895:i*50)/1000).toFixed(2)+' s'
}
seek.oninput=()=>{pause();draw()}
play.onclick=()=>{
 if(timer)return pause()
 if(+seek.value===38||+seek.value===24)seek.value=0
 draw();play.textContent='Pause'
 const origin=performance.now()-50*Number(seek.value)
 timer=setInterval(()=>{
  const next=Math.min(38,Math.floor((performance.now()-origin)/50))
  if(+seek.value!==next){seek.value=next;draw()}
  if(next===38)pause()
 },25)
}
const extra=[]
for(const [h,label] of Object.entries(names)){
 const row=el('ablation').insertRow()
 const score=i=>count(checks.filter(r=>r[0]===h&&r[1]===i))
 for(const text of [label,score(1)+'/27',score(2)+'/27',count(runs(h,true))+'/27'])row.insertCell().textContent=text
 extra.push(label+' '+score(0)+' → '+score(3))
}
el('extra').textContent='On 18 additional settings per hand (91 and 98 g, μ 0.19 / 0.41 / 0.60, Y −8 / +4 / +8 mm), previous → new holds were '+extra.join(', ')+'.'
async function render(){
 pause()
 const rev=++token
 play.disabled=seek.disabled=true
 const mass=+el('mass').value
 el('summary').replaceChildren()
 for(const [h,label] of Object.entries(names)){
  const tr=el('summary').insertRow()
  tr.insertCell().textContent=label
  for(const fit of [false,true]){
   const b=document.createElement('button')
   b.textContent=count(runs(h,fit).filter(r=>r[2]===mass))+'/9'
   b.setAttribute('aria-pressed',h===hand&&fit===newFit)
   b.onclick=()=>{hand=h;newFit=fit;render()}
   tr.insertCell().append(b)
  }
  tr.insertCell().textContent=count(runs(h,false))+' → '+count(runs(h,true))+' /27'
 }
 const all=pairs(tests.filter(r=>r[0]===hand))
 const list=all.filter(([r])=>r[2]===mass&&Array.isArray(r[1])===newFit)
 el('rows').replaceChildren()
 list.forEach((pair,i)=>{
  const tr=el('rows').insertRow()
  const [[,,g,m,y,,a],[,,,,,,b]]=pair
  tr.className=trial===i?'active':''
  tr.onclick=()=>{trial=i;render()}
  const max=k=>Math.max(a[k],b[k])
  for(const text of [m,y,a.reason===b.reason?a.reason:'split',Math.min(a.held,b.held),max('peak').toFixed(1),max('tilt').toFixed(1)+'°',max('drop').toFixed(2)])tr.insertCell().textContent=text
  tr.tabIndex=0;tr.onkeydown=e=>{if(e.key==='Enter')tr.click()}
 })
 const [,t,,mu,y]=list[trial][0]
 el('title').textContent=names[hand]+' · '+(newFit?'New pose':'Previous')+' · μ '+mu+' · '+y+' mm'
 const [yaw,x,dy,z,gain,thumb,pitch]=newFit?chosen[hand]:[t,0,0,0,1,1,0]
 el('plan').textContent='Yaw '+yaw.toFixed(1)+'° · Pitch '+pitch.toFixed(1)+'° · XYZ shift '+[x,dy,z].map(v=>v.toFixed(1)).join(', ')+' mm · Closure ×'+gain.toFixed(2)+(hand==='dex1'?'':' · Thumb ×'+(thumb*gain).toFixed(2))
 const [records,links,hulls]=await Promise.all([read('canonical/can-'+hand+'.json'),visuals(hand),read('beef-profile/'+hand+'.json')])
 if(rev!==token)return
 frames=records[all.indexOf(list[trial])]
 if(active!==hand){rig.geometry(item,hulls,frames[0][0].length,null,links);active=hand}
 draw();play.disabled=seek.disabled=false
}
el('mass').onchange=render
await render()
const shelf=await read('canonical/can-shelf.json')
let choice=['brainco',90]
function shelfTable(){
 el('shelfRows').replaceChildren()
 for(const [h,label] of Object.entries(names)){
  const tr=el('shelfRows').insertRow()
  tr.insertCell().textContent=label
  for(const [angle,mode] of [[0,'Top'],[45,'Diagonal'],[90,'Side'],['slide','Slide in']]){
   const cases=shelf.filter(([k,g,t])=>k===h&&g===+el('gap').value&&angle===t)
   const scores={}
   for(const [,,,,pair] of cases){
    const reason=pair[0].reason===pair[1].reason?pair[0].reason:'split'
    scores[reason]=(scores[reason]||0)+1
   }
   const b=document.createElement('button')
   b.textContent=(scores.held||0)+'/'+cases.length
   b.onclick=()=>{choice=[h,angle];shelfTable()}
   const on=h===choice[0]&&angle===choice[1]
   b.setAttribute('aria-pressed',on)
   if(on)el('failure').textContent=[label,mode,...Object.entries(scores).map(([k,v])=>v+' '+k)].join(' · ')
   tr.insertCell().append(b)
  }
 }
}
el('gap').onchange=shelfTable
shelfTable()
