import {analyze,retarget} from './tracks.mjs'
const $=id=>document.getElementById(id),v=$('filmVideo'),overlay=$('overlay'),ctx=overlay.getContext('2d')
let report,task,url,busy=false,aborter,stopTime,selected,token=0
const visible=(id,on)=>$(id).hidden=!on
const main=on=>{document.querySelector('main').hidden=!on;document.querySelector('footer').hidden=!on;visible('back',!on);visible('player',!on)}
function draw(boxes=[],hands=[],path=[]){
 const w=overlay.width=v.videoWidth||640,h=overlay.height=v.videoHeight||360
 ctx.lineWidth=w/300;ctx.lineJoin='round'
 ctx.strokeStyle='#4af2a5'
 for(const b of boxes){
  ctx.strokeRect((b.x-b.w/2)*w,(b.y-b.h/2)*h,b.w*w,b.h*h)
  ctx.fillStyle='#0a2136';ctx.font='bold '+w/50+'px system-ui'
  const txt=b.label||'hand estimate',x=Math.max(2,(b.x-b.w/2)*w),y=Math.max(w/40,(b.y-b.h/2)*h)
  ctx.fillRect(x,y-w/40,ctx.measureText(txt).width+10,w/40);ctx.fillStyle='white';ctx.fillText(txt,x+4,y-3)
 }
 ctx.fillStyle='#ffb936'
 for(const hand of hands)for(const [x,y] of hand){ctx.beginPath();ctx.arc(w*x,h*y,w/175,0,7);ctx.fill()}
 ctx.strokeStyle='#ffbc32';ctx.beginPath()
 path.forEach((p,i)=>i?ctx.lineTo(p.x*w,p.y*h):ctx.moveTo(p.x*w,p.y*h));ctx.stroke()
}
function paint(){
 if(!selected||busy)return
 const t=v.currentTime
 const near=selected.points.reduce((a,b)=>Math.abs(b.t-t)<Math.abs(a.t-t)?b:a)
 draw(Math.abs(near.t-t)<.16?[near]:[],[],selected.points.filter(p=>p.t<=t+.02))
 if(stopTime&&t>=stopTime){v.pause();stopTime=null}
}
function follow(){paint();if(!v.paused)requestAnimationFrame(follow)}
v.onplay=()=>{stopTime??=v.duration;follow()}
function pick(){
 selected=report.events[+$('events').value]
 if(!selected)return
 v.pause();stopTime=null;v.currentTime=selected.peak
 const kind=selected.track?'Detector track '+selected.track:'Hand position only'
 $('info').textContent=kind+' · '+selected.points.length+' samples · '+(selected.handFrames?'Hand visible':'No hand confirmation')+' · '+(selected.motionChecks>=3?'Checked against background motion':'Limited camera-motion evidence')+'. Track end is an estimated release. Yellow shows the path.'
}
function finish(){
 busy=false;visible('bar',false);visible('stop',false);visible('replace',true)
}
async function load(file){
 if(!file||busy)return
 const id=++token
 busy=true;aborter=new AbortController();const signal=aborter.signal
 selected=report=task=window.localDemo=null;stopTime=null
 $('player').removeAttribute('src');main(true)
 if(url?.startsWith('blob:'))URL.revokeObjectURL(url)
 const name=file.name||'Overnight stocking'
 url=file==='sample'?'./stocking.mp4':URL.createObjectURL(file)
 for(const key of ['empty','replace','review','problem'])visible(key,false)
 for(const key of ['analysis','bar','stop'])visible(key,true)
 $('state').textContent='Loading video and vision models…';$('name').textContent=name;$('info').textContent='';$('bar').value=0
 v.controls=false;v.pause();draw()
 try{
  await new Promise((resolve,reject)=>{
   v.onloadeddata=resolve;v.onerror=()=>reject(Error('Cannot decode this video. Try an H.264 MP4.'));v.src=url;v.load()
  })
  if(!(v.duration>0&&Number.isFinite(v.duration)))throw Error('A video file with a known duration is required.')
  const {scan}=await import('./perceive.mjs')
  const frames=await scan(v,(ratio,f)=>{
   $('bar').value=ratio
   $('state').textContent='Analyzing '+f.t.toFixed(1)+' / '+v.duration.toFixed(1)+' s · '+f.boxes.length+' detections · '+f.hands.length+' hands'
   draw(f.boxes,f.hands)
  },signal)
  report=analyze(frames,v.duration);task=retarget(report,name)
  report.hands=frames.filter(f=>f.hands.length).map(({t,hands})=>({t,hands}))
  finish();v.controls=true;v.onseeked=paint;visible('review',true)
  const events=report.events
  $('state').textContent=report.tracks.length+' linked tracks · '+events.length+' possible transfer'+(events.length===1?'':'s')+' · '+events.filter(e=>!e.track).length+' hand-only estimates'+(events.length>24?' · First 24 mapped':'')
  $('events').replaceChildren(...events.map((e,i)=>new Option((i+1)+' · '+e.label+' · '+e.start.toFixed(2)+'–'+e.release.toFixed(2)+' s',i)))
  for(const key of ['run','watch','events'])visible(key,events.length>0)
  if(events.length)pick()
  else{v.currentTime=0;draw();$('info').textContent='No reliable shelf transfer found. You can download the detections or try a clip with clearer product movement.'}
 }catch(e){
  if(id!==token)return
  finish();visible('analysis',false);visible('empty',true);visible('replace',false)
  if(!signal.aborted){visible('problem',true);$('problem').textContent=e.message}
 }
}
$('file').onchange=e=>{load(e.target.files[0]);e.target.value=''}
$('choose').onclick=$('replace').onclick=()=>$('file').click()
$('example').onclick=()=>load('sample')
$('stop').onclick=()=>{aborter.abort();$('state').textContent='Cancelling…'}
$('events').onchange=pick
$('watch').onclick=()=>{v.currentTime=selected.start;stopTime=selected.release;v.play()}
$('json').onclick=()=>{
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([JSON.stringify({coordinateSystem:'Normalized image coordinates from top left, seconds. Boxes use center x/y and width/height. Gaps are unknown.',task,report})],{type:'application/json'}))
 a.download='rgb-tracks.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000)
}
$('run').onclick=()=>{
 v.pause();window.localDemo={task,url};main(false)
 $('player').src='./dex.html?mode=local'
}
$('back').onclick=()=>{$('player').removeAttribute('src');main(true);paint()}
document.ondragover=e=>{e.preventDefault();document.body.classList.add('drop')}
document.ondragleave=()=>document.body.classList.remove('drop')
document.ondrop=e=>{e.preventDefault();document.body.classList.remove('drop');load(e.dataTransfer.files[0])}
