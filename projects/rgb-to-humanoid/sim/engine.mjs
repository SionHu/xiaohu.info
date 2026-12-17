import load from './mujoco.js'
export async function create(xml,plan,motion,contactMotion=null){
 const mj=await load(), M=mj.MjModel.from_xml_string(xml),D=new mj.MjData(M)
 const {events,fps}=plan,dt=.004, end=plan.duration??121.3
 const count=plan.names.length, stride=M.nq-7*count,vel=stride-1,prop=M.nbody-count-(plan.staticBodies??3),wrists=plan.wrists||[23,37],pads=plan.pads||3,first=M.body_geomadr[prop]
 const handGeoms=Array.from({length:first-6},(_,i)=>i+6)
 const shells=handGeoms.filter(i=>M.geom_group[i]===4)
 const padIds=handGeoms.filter(i=>M.geom_group[i]!==4)
 if(padIds.length!==2*pads)throw Error('Invalid fingertip configuration')
 const centers=plan.centers||[[.134,-.049,0],[.134,.049,0]]
 const wrench=new mj.DoubleBuffer(6)
 function normalForce(index){
  mj.mj_contactForce(M,D,index,wrench)
  return wrench.GetView()[0]
 }
 // Keep contact tuning separate from assisted replay. Only the robot has
 // added joint inertia. Object masses, velocities and forces are untouched.
 const inertia=M.dof_armature.slice(),ratio=M.opt.impratio
 const padDefaults=padIds.map(i=>[M.geom_condim[i],M.geom_friction[3*i+2]])
 const defaults=[M.geom_solref[2*padIds[0]],M.geom_friction[3*padIds[0]],M.geom_solimp[5*padIds[0]]]
 function padMaterial(){
  const raw=!assist&&!reference
  M.dof_armature.set(inertia)
  if(raw)M.dof_armature.fill(.08,6,vel)
  M.opt.impratio=raw?40:ratio
  const [time,mu,imp]=!assist&&!reference?[.008,2,.9]:defaults
  for(const [index,i] of padIds.entries()){
   M.geom_condim[i]=raw?6:padDefaults[index][0]
   M.geom_friction[3*i+2]=raw?.005:padDefaults[index][1]
   M.geom_solref[2*i]=time;M.geom_friction[3*i]=mu;M.geom_solimp[5*i]=imp
  }
 }
 function tool(j,e,a){
  const id=wrists[j],c=centers[j],X=D.xpos,A=D.xmat,angle=a[3]*Math.PI/180
  const off=e.i!==5?[0,0,0]:plan.mode==='dex1'?[0,-.162*Math.sin(angle),.162*Math.cos(angle)]:[0,0,.05]
  if(plan.spacing){
   const u=tick*dt*fps,k=Math.floor(u),a=plan.spacing[k]||0,b=plan.spacing[k+1]||0
   const separation=(a+(b-a)*(u-k))*(j===0?1:-1)
   off[1]-=separation*Math.sin(angle);off[2]+=separation*Math.cos(angle)
  }
  return [0,1,2].map(l=>X[3*id+l]+c[0]*A[9*id+3*l]+c[1]*A[9*id+3*l+1]-off[l])
 }
 let assist=true, reference=false,tick=0, free=false,drag=null
 function robot(t){
  let f=Math.min(t*fps,motion.length/stride-1.001),i=Math.floor(f),a=f-i
  // The contact-only fit changes arm and finger joints, never object poses.
  const track=!assist&&!reference&&contactMotion&&(i+2)*stride<=contactMotion.length?contactMotion:motion
  const q=D.qpos
  for(let j=0;j<stride;j++) q[j]=track[i*stride+j]*(1-a)+track[i*stride+j+stride]*a
  const v=D.qvel;v.fill(0,0,vel)
  if(!free)for(let j=0;j<vel;j++){if(j>=3&&j<6)continue;const h=i*stride+j+(j>=6?1:0);v[j]=fps*(track[h+stride]-track[h])}
  // Hold Dex1 open through the approach, then close around the carton.
  if(plan.mode==='dex1'&&!assist&&!reference&&t>12.68&&t<13.02){
   for(const j of [38,39]){
    const opening=.0245-.013*Math.max(0,(t-12.91)/.11)
    if(q[j]<opening){q[j]=opening;v[j-1]=free||t<12.91?0:-.013/.11}
   }
  }
 }
 function pose(i,p){
  let [x,y,z,r]=p,h=r*Math.PI/360
  D.qpos.set([x/100,y/100,.76+z/100,Math.cos(h),Math.sin(h),0,0],stride+7*i)
  D.qvel.fill(0,vel+6*i,vel+6+6*i)
 }
 function sample(e,t){
  let n=e.pts.length-1,v=Math.max(0,Math.min(1,(t-e.t)/(e.u-e.t)))*n,i=Math.min(n-1,Math.floor(v)),a=v-i
  return e.pts[i].map((x,j)=>x+(e.pts[i+1][j]-x)*a*a*(3-2*a))
 }
 // Cartesian grip servo. The six props remain free joints throughout integration.
 function grip(e,a){
  // Two hand grasp centers in wrist-yaw coordinates. Select the closer hand at handoff.
  let best=Infinity,target
  for(let j=0;j<2;j++){
   const point=tool(j,e,a)
   const d=Math.hypot(...point.map((x,l)=>x-a[l]/100-(l===2?.76:0)))
   if(d<best){best=d;target=point}
  }
  return {best,target}
 }
 const engaged=new Set()
 const lastContact=new Int32Array(count).fill(-100)
 function recordTouches(){
  const list=D.contact
  for(let k=0;k<D.ncon;k++){
   const c=list.get(k),a=Math.min(c.geom1,c.geom2),b=Math.max(c.geom1,c.geom2)
   const id=M.geom_bodyid[b]-prop
   if(padIds.includes(a)&&id>=0&&id<count&&c.dist<=0)lastContact[id]=tick
   c.delete()
  }
  list.delete()
 }
 let maxGap=0,misses=0
 function guide(e,t){
  const i=e.i,k=stride+7*i,j=vel+6*i,q=D.qpos,v=D.qvel,F=D.qfrc_applied
  const a=sample(e,t),b=sample(e,t+dt),mass=M.body_mass[i+prop]
  const {best,target}=grip(e,a)
  maxGap=Math.max(maxGap,best)
  if(best>.045||Math.hypot(...target.map((x,l)=>x-q[k+l]))>.055){misses++;return}
  for(let l=0;l<3;l++){
   const reference=a[l]/100+(l===2?.76:0)
   const weight=Math.max(0,Math.min(1,(e.u-t-.065)/.12,(t-e.t)/.1))
   const error=reference+weight*(target[l]-reference)-q[k+l]
   const speed=(b[l]-a[l])/(100*dt)
   F[j+l]=mass*(14400*error+220*(speed-v[j+l])+(l===2?9.81:0))
  }
  const h=a[3]*Math.PI/360,c=Math.cos(h),s=Math.sin(h)
  const [w,x,y,z]=q.subarray(k+3,k+7)
  const err=[s*w-c*x,-c*y-s*z,s*y-c*z]
  for(let l=0;l<3;l++){
   const speed=l===0?(b[3]-a[3])*Math.PI/(180*dt):0
   F[j+3+l]=M.body_inertia[(i+prop)*3+l]*((plan.mode==='dex1'?66000:28800)*err[l]+220*(speed-v[j+3+l]))
  }
 }
 function contacts(t){
  // Only enable fingertip interaction with the selected pickup during assisted replay.
  const mask=M.geom_conaffinity
  mask.fill(free||!assist||reference?((1<<count)-1)<<3:0,6,first)
  // Full link hulls for interactive manipulation. The fitted rollout uses pad contacts.
  if(!free)for(const i of shells)mask[i]=0
  if(free||!assist||reference)return
  for(const e of events)if(t>=e.t&&t<e.u-.055){
   const a=sample(e,t)
   for(let j=0;j<2;j++){
    const point=tool(j,e,a),offset=pads*j
    if(Math.hypot(...point.map((x,l)=>x-a[l]/100-(l===2?.76:0)))<.026)
     for(let l=0;l<pads;l++)mask[padIds[offset+l]]=8<<e.i
   }
  }
 }
 function step(){
  if(!free&&tick*dt>=end)return
  let t=tick*dt
  robot(t);mj.mj_kinematics(M,D);contacts(t);D.qfrc_applied.fill(0)
  if(free){
   // A bounded spring lets contacts oppose the cursor even during rapid drags.
   if(drag){
    const {i,p}=drag,k=stride+7*i,j=vel+6*i,h=p[3]*Math.PI/360
    const [w,x,y,z]=D.qpos.subarray(k+3,k+7),c=Math.cos(h),sn=Math.sin(h)
    const diff=[sn*w-c*x,-c*y+sn*z,-sn*y-c*z],sign=c*w+sn*x<0?-1:1
    for(let l=0;l<3;l++){
     const delta=p[l]/100+(l===2?.76:0)-D.qpos[k+l]
     const speed=Math.max(-1.2,Math.min(1.2,30*delta))
     D.qfrc_applied[j+l]=M.body_mass[prop+i]*(65*(speed-D.qvel[j+l])+(l===2?9.81:0))
     D.qfrc_applied[j+3+l]=M.body_inertia[3*(prop+i)+l]*(1500*sign*diff[l]-55*D.qvel[j+l+3])
    }
   }
  }
  else if(!reference&&assist)for(let e of events)if(t>=e.t-1e-7&&t<e.u){
   // Require a fresh touch, allowing 60 ms for brief contact chatter at handoff.
   if(!engaged.has(e)){
    mj.mj_forward(M,D)
    recordTouches()
    if(lastContact[e.i]===tick)engaged.add(e)
   }
   if(engaged.has(e)&&tick-lastContact[e.i]<=15)guide(e,t)
  }
  if(!assist&&!reference&&!free){
   // Compensate robot gravity and velocity bias up to the first free prop.
   mj.mj_forward(M,D)
   D.qfrc_applied.set(D.qfrc_bias.subarray(0,vel))
  }
  mj.mj_step(M,D)
  if(!free&&assist&&!reference)recordTouches()
  if(!free){
   tick++
   if(reference)referenceObjects(tick*dt)
  }
  robot(tick*dt)

 }
 function referenceObjects(t){
  for(let i=0;i<count;i++){
   const initial=plan.objects?.[i].initial
   if(initial)pose(i,[initial[0]*100,initial[1]*100,(initial[2]-.76)*100,initial[3]])
  }
  for(const e of events)if(e.t<=t)pose(e.i,sample(e,t))
 }
 function resume(){
  free=false;drag=null;engaged.clear();lastContact.fill(-100);D.qfrc_applied.fill(0)
  padMaterial();robot(tick*dt);mj.mj_kinematics(M,D);contacts(tick*dt);mj.mj_forward(M,D)
 }
 function seek(t){
  padMaterial()
  free=false;drag=null;engaged.clear();lastContact.fill(-100);mj.mj_resetData(M,D);tick=Math.round(t/dt)
  referenceObjects(t)
  robot(t);mj.mj_kinematics(M,D);contacts(t);mj.mj_forward(M,D)
 }
 seek(0)
 return {M,D,shells,padIds,normalForce,resume,stride,prop,first,get pickups(){return engaged.size},get reference(){return reference},set reference(v){reference=v},get assist(){return assist},set assist(v){assist=v},get maxGap(){return maxGap},get misses(){return misses},step,seek,forward:()=>mj.mj_forward(M,D),get time(){return tick*dt},get free(){return free},set free(v){free=v},set drag(v){drag=v},pose,end}
}
