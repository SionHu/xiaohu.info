export function showReference(task){
 const $=id=>document.getElementById(id),v=$('human')
 document.querySelector('footer').hidden=true
 for(const item of document.querySelectorAll('main>canvas,main>aside,main>nav,#videoBox,#loading'))item.hidden=true
 $('reference').hidden=false
 let selection=task.events[0]
 const clip=$('clip')
 clip.removeAttribute('src');clip.load()
 v.preload='auto'
 const items=task.events.map(e=>{
  const b=document.createElement('button')
  b.textContent=e.id+' · '+e.release.toFixed(2)+' s · Stack '+e.column+' / level '+e.row
  b.onclick=()=>pick(e);$('events').appendChild(b);return b
 })
 function pick(e){
  selection=e;v.pause();if(v.readyState)v.currentTime=e.evidenceFrame/task.fps
  items.forEach((b,i)=>b.classList.toggle('selected',e.id===i+1))
  $('evidence').textContent=e.instruction+'  ·  '+e.labels.length+' bands at '+(e.evidenceFrame/task.fps).toFixed(2)+' s'
  $('overlay').innerHTML=e.labels.map(([x,y])=>'<rect x="'+(x-37)+'" y="'+(y-12)+'" width="74" height="24" rx="6" stroke="#32ffb2" stroke-width="4" fill="none"/>').join('')
 }
 v.onloadedmetadata=()=>pick(selection)
 v.src='./stocking.mp4'
 v.load()
 v.onseeking=()=>{if(Math.abs(v.currentTime-selection.evidenceFrame/task.fps)>.025)$('overlay').innerHTML=''}
 v.onplay=()=>{$('overlay').innerHTML='';$('evidence').textContent='Original RGB · 46 seconds'}
 v.ontimeupdate=()=>{if(!v.paused){
  const e=task.events.find(e=>v.currentTime<=e.release)??task.events.at(-1)
  $('evidence').textContent=e.instruction
  items.forEach((b,i)=>b.classList.toggle('selected',i===e.id-1))
 }}
}
