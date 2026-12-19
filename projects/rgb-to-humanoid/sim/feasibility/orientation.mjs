// The worker has no DOMParser. Replace only the exported wrist and its slide axes.
export function applyOrientation(p,frame){
 if(!frame.angle.some(Boolean))return
 const dual=Boolean(frame.transforms.L_)
 const width=p.adr.length/(dual?2:1)
 for(const [prefix,t] of Object.entries(frame.transforms)){
  const replace=(pattern,key,values)=>{
   let hits=0
   p.xml=p.xml.replace(pattern,tag=>{
    hits++
    if(!tag.includes(key+'="'))throw Error('Missing '+key)
    return tag.replace(new RegExp(key+'="[^"]+"'),key+'="'+values.join(' ')+'"')
   })
   if(hits!==1)throw Error('Unexpected wrist model')
  }
  replace(new RegExp('<body name="'+prefix+'wrist"[^>]*>','g'),'quat',t.quat)
  t.axes.forEach((axis,i)=>replace(new RegExp('<joint [^>]*name="'+prefix+'a'+i+'"[^>]*>','g'),'axis',axis))
  const j=prefix?width:0
  for(const {keys} of p.plans)for(const key of keys){
   key[j]+=prefix?-frame.shift[0]:frame.shift[0]
   key[j+1]+=frame.shift[1]
   key[j+2]+=frame.shift[2]
  }
 }
}
export function poseName(angle){
 const i=angle.findIndex(v=>v!==0)
 return i<0?'Original':['Roll','Pitch','Yaw'][i]+' '+(angle[i]>0?'+':'')+angle[i]+'°'
}
export function choosePose(seed,frames,evaluate){
 const orientations=frames.map(frame=>{
  const {decision,reason,runs}=evaluate({...seed,wrist:frame})
  const held=Math.min(...runs.map(r=>r.held))
  const lift=Math.min(...runs.map(r=>r.lift))
  const error=Math.max(...runs.map(r=>r.error??240))
  const score=reason==='Initial overlap'?-100:
   12*Number(['stack','placed'].includes(decision))+held/80+Math.min(1,Math.max(0,lift)/105)
   -Math.min(1,error/240)-4*Number(decision==='review')-3*Number(['blocked','overlap','collision'].includes(decision))
  return {angle:frame.angle,decision,reason,held,lift,error,score,mu:.48,offset:0}
 })
 const best=orientations.reduce((a,b)=>a.score>=b.score?a:b)
 if(best.score===-100)throw Error('All wrist poses start in collision.')
 return {...seed,orientations,angle:best.angle,wrist:frames[orientations.indexOf(best)]}
}
