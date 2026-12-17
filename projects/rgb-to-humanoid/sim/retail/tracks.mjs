// Image coordinates are fractions of the original frame. A track has gaps
// when the detector loses an item. No missing observations are interpolated.
const norm=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y)
const area=b=>b.w*b.h
const median=a=>a.slice().sort((x,y)=>x-y)[Math.floor(a.length/2)]||0
const sizeChange=(p,q)=>Math.abs(Math.log(area(p)/area(q)))
const portable=new Set('bottle,cup,bowl,banana,apple,orange,sandwich,broccoli,carrot,donut,book,box,remote,cell phone,scissors,toothbrush,mouse,wine glass,spoon,fork,knife,baseball,tennis ball,sports ball'.split(','))
const grip=h=>({x:(h[1][0]+h[3][0]+h[5][0])/3,y:(h[1][1]+h[3][1]+h[5][1])/3})
function overlap(a,b){
 const width=Math.min(a.x+a.w/2,b.x+b.w/2)-Math.max(a.x-a.w/2,b.x-b.w/2)
 const height=Math.min(a.y+a.h/2,b.y+b.h/2)-Math.max(a.y-a.h/2,b.y-b.h/2)
 return Math.max(0,width)*Math.max(0,height)/Math.min(area(a),area(b))
}
export function analyze(frames,duration){
 const tracks=[],proposals=[],active=[]
 for(const {t,hands,boxes} of frames){
  const selected=[]
  for(const b of boxes){
   if(!portable.has(b.label)||area(b)<.003||area(b)>.55||b.w>.76||b.h>.94||selected.some(a=>overlap(a,b)>.8))continue
   const held=hands.map(grip).some(p=>Math.abs(p.x-b.x)<b.w*.65+.038&&Math.abs(p.y-b.y)<b.h*.65+.045)
   selected.push({...b,t,held})
  }
  const links=[]
  for(let k=active.length-1;k>=0;k--){
   const tr=active[k],p=tr.points.at(-1)
   if(t-p.t>.51){active.splice(k,1);continue}
   for(const b of selected){
    if(b.label!==tr.label||sizeChange(b,p)>1.35)continue
    const d=norm(p,b),gate=Math.min(.25,.04+.46*Math.sqrt(area(p))+.2*(t-p.t))
    if(d>gate)continue
    links.push({tr,b,cost:d+.064*sizeChange(b,p)+.08*(t-p.t)-.046*overlap(p,b)})
   }
  }
  const used=new Set()
  for(const {tr,b} of links.sort((a,b)=>a.cost-b.cost)){
   if(used.has(b)||tr.points.at(-1).t===t)continue
   used.add(b);tr.points.push(b)
  }
  for(const b of selected)if(!used.has(b)){
   const tr={id:tracks.length+1,label:b.label,points:[b]};tracks.push(tr);active.push(tr)
  }
 }
 const visible=tracks.filter(v=>v.points.length>=3)
 for(const tr of visible){
  const pts=tr.points
  if(pts.length<4)continue
  for(let j=0;j<pts.length;j++){
   const p=pts[j]
   if(area(p)<.035&&!p.held)continue
   const part=pts.filter(b=>Math.abs(b.t-p.t)<1.45)
   if(part.length<4||area(p)<Math.max(...part.map(area)))continue
   const end=part.at(-1),first=part[0]
   const up=Math.max(...part.map(b=>b.y))-end.y
   const shrink=area(p)/area(end),touch=part.filter(q=>q.held).length
   const travel=Math.max(...part.map(b=>norm(b,end)))
   const conf=median(part.map(b=>b.score))
   if(travel<.115||up<.078||end.t-p.t<.14||conf<.30)continue
   if(!touch&&(shrink<1.65||area(p)<.055||p.y<.44||p.x<.14||p.x>.86))continue
   if(!touch&&tr.label!=='bottle'&&tr.label!=='cup'&&tr.label!=='bowl')continue
   const score=conf+.2*Math.min(2,travel)+.12*Math.min(2,Math.log(shrink))+.09*Math.min(3,touch)
   proposals.push({track:tr.id,label:tr.label,start:first.t,release:end.t,peak:p.t,score,handFrames:touch,points:part})
  }
 }
 // For products outside the detector vocabulary, retain separate hand-only
 // candidates. They must never be presented as measured object tracks.
 let reach=[]
 function flush(){
  if(reach.length>=4){
   const first=reach[0],last=reach.at(-1)
   if(first.y-last.y>.255&&last.y<.55&&last.t-first.t>=.48){
    proposals.push({label:'hand proxy',track:null,start:first.t,release:last.t,peak:reach[Math.floor(reach.length/2)].t,handFrames:reach.length,points:reach,score:.35+Math.min(.34,(first.y-last.y)*.35)})
   }
  }
  reach=[]
 }
 for(const f of frames){
  const prev=reach.at(-1)
  if(prev&&f.t-prev.t>.51)flush()
  const near=reach.at(-1)
  const points=f.hands.map(grip).map(p=>({...p,t:f.t,w:.1,h:.15}))
  if(!points.length)continue
  const g=points.sort((a,b)=>near?norm(a,near)-norm(b,near):b.y-a.y)[0]
  if(near&&(g.y>near.y+.19||g.t-reach[0].t>2.3||Math.abs(g.x-near.x)>.37))flush()
  if(!reach.length&&g.y<.44)continue
  reach.push(g)
 }
 flush()
 // Compare candidate displacement with the median displacement of nearby
 // co-visible detections. Leave uncertainty explicit when anchors disappear.
 for(const e of proposals){
  const residual=[]
  for(let j=1;j<e.points.length;j++){
   const p=e.points[j-1],q=e.points[j],flow=[]
   for(const tr of visible){
    if(tr.id===e.track)continue
    const a=tr.points.find(v=>v.t===p.t),b=tr.points.find(v=>v.t===q.t)
    if(a&&b)flow.push([b.x-a.x,b.y-a.y])
   }
   if(flow.length>=3)residual.push(Math.hypot(q.x-p.x-median(flow.map(d=>d[0])),q.y-p.y-median(flow.map(d=>d[1]))))
  }
  e.motionChecks=residual.length
  e.relativeMotion=residual.length?median(residual):null
 }
 const events=[]
 for(const e of proposals.sort((a,b)=>b.score-a.score)){
  if(e.motionChecks>=3&&e.relativeMotion<.014&&!e.handFrames)continue
  if(events.some(v=>Math.min(v.release,e.release)-Math.max(v.start,e.start)>.12||Math.abs(v.peak-e.peak)<.8))continue
  events.push(e)
 }
 events.sort((a,b)=>a.start-b.start)
 return {duration,tracks:visible,events}
}

// Retarget the direction, excursion and timing into the reachable shelf.
// Neither monocular depth nor SKU dimensions are claimed to be measured.
export function retarget(report,name){
 const slots=[0,0,0,0,0],events=[]
 const bottle=report.events.length<=5&&report.events.every(e=>e.label==='bottle')
 for(const e of report.events.slice(0,24)){
  const top=e.points.at(-1),low=e.points.reduce((a,b)=>a.y>b.y?a:b)
  const avg=e.points.reduce((s,p)=>s+p.x,0)/e.points.length
  const wanted=Math.max(0,Math.min(4,Math.round(2+(low.x-top.x)*6)))
  const idx=slots.map((n,i)=>i).filter(i=>slots[i]<(bottle?1:5)).sort((a,b)=>Math.abs(a-wanted)-Math.abs(b-wanted))[0]
  const row=++slots[idx],column=idx+1
  const clearance=Math.min(.022,Math.max(0,(low.y-top.y)*.038))
  const bow=Math.max(-.022,Math.min(.022,(avg-(low.x+top.x)/2)*.15))
  const pace=Math.min(1.32,Math.max(.96,(e.release-e.start)/1.6))
  const start=Math.max(events.at(-1)?.release||0,e.start)
  events.push({...e,id:events.length+1,start,column,row,clearance,bow,pace,
   instruction:'Move the '+(bottle?'bottle':'cylinder')+' proxy to shelf slot '+column+', level '+row+'.'})
 }
 return {source:name,automatic:true,shape:bottle?'bottle':'cylinder',duration:report.duration,events,method:'Automatic 2D detections and reach candidates. Object scale, depth, association and contact timing are uncertain. Shelf slots use relative image movement. Rows are assigned by occupancy. Simulated dimensions are assigned by the gripper model.'}
}

// Rebuild only the dynamic props for the new task. MJCF dimensions are
// conservative gripper-compatible assumptions, not measured product sizes.
export function adaptProps(xml,task){
 if(!task.automatic)return xml
 const n=task.events.length
 return xml.replace(/<body name="can(\d+)" pos="[^"]+">.*?<\/body>/g,(block,id)=>{
  const i=Number(id)
  if(i>=n)return ''
  const event=task.events[i]
  if(task.shape==='bottle'){
   const body='<geom type="cylinder" size=".034 .047" pos="0 0 -.027" mass=".086" friction="1.1 .005 .001" solref=".009 1" condim="4" contype="1" conaffinity="7"/>'
   const neck='<geom type="cylinder" size=".016 .012" pos="0 0 .032" mass=".004" contype="1" conaffinity="7"/>'
   return '<body name="can'+i+'" pos=".33 '+(-1.197+i*.122)+' .974"><freejoint/>'+body+neck+'</body>'
  }
  const level=Math.min(2-i%3,n-i-1)
  return block.replace(/pos="[^"]+"/,'pos=".33 '+(-1.197+Math.floor(i/3)*.122)+' '+(.918+level*.036)+'"')
 })
}
