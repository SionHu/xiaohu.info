import {adaptProps} from './tracks.mjs'
import {configure,scenario} from './scenario.mjs'
import load from '../mujoco.js'
const sub=(a,b)=>a.map((x,i)=>x-b[i]),cross=([x,y,z],[a,b,c])=>[y*c-z*b,z*a-x*c,x*b-y*a],dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0)
function solve(A,b){
 for(let i=0;i<6;i++){
  const d=A[i][i]
  for(let k=i;k<6;k++)A[i][k]/=d
  b[i]/=d
  for(let j=0;j<6;j++)if(j!==i){
   const f=A[j][i];b[j]-=f*b[i]
   for(let k=i;k<6;k++)A[j][k]-=f*A[i][k]
  }
 }
 return b
}
export async function build(xml,seed,steps,task,env=scenario(0)){
 if(!task.events.length||task.events.length>24)throw Error('Expected 1 to 24 actions')
 xml=adaptProps(configure(xml,env),task)
 const bottle=task.shape==='bottle'
 let elapsed=0,lowGrip=false,sourceTime=0
 const samples=[],lifts=new Set()

 const mj=await load(),M=mj.MjModel.from_xml_string(xml),D=new mj.MjData(M),K=new mj.MjData(M),dt=M.opt.timestep
 const wrench=new mj.DoubleBuffer(6)
 const home=[.34,.13,1.05],open=0,close=1
 // Robot pose is prescribed through IK. Only the seven Dex3 joints use position
 // actuators. The free objects start at qpos 50 and are free throughout a run.
 const pos=i=>Array.from(D.qpos.slice(50+7*i,53+7*i))
 let force=0,offset=[0,0,0],lost=0,origin,slide,goal,level,slip,boost,adaptive=true,phase,cycle,tick,path,start,peak,drag,grip,err,finished,placed,history,run,stage
 const pads=[26,28,30].map(b=>M.body_geomadr[b])
 function friction(low){
  lowGrip=low
  for(const g of pads)M.geom_friction.set(low?[.0001,.00001,.00001]:[env.friction,.006,.0002],3*g)
 }
 function reset(){
  friction(false);samples.length=elapsed=sourceTime=0;lifts.clear()
  mj.mj_resetData(M,D);D.qpos.set(seed);K.qpos.set(seed);D.ctrl.set(seed.slice(29,36))
  mj.mj_forward(M,D);phase='Ready';cycle=tick=peak=err=placed=0;run=finished=false;drag=null;history=[];start=home;grip=open;path=null;force=lost=0;offset=[0,0,0];boost=slip=0;slide=origin=-1.327;D.qpos[1]=seed[1]+slide;K.qpos.set(seed);gait();D.qpos.set(K.qpos.subarray(7,19),7);mj.mj_forward(M,D)
 }
 function ik(target){
  const q=K.qpos
  for(let it=0;it<5;it++){
   mj.mj_kinematics(M,K);mj.mj_comPos(M,K)
   const r=K.xmat.subarray(207,216),p=Array.from(K.xpos.slice(69,72),(x,i)=>x+.128*r[i*3]-.067*r[i*3+1])
   const e=[...sub(target,p),.1*(r[4]+r[8]),.1*(r[6]-r[1]),.1*(-r[2]-r[3])]
   err=Math.hypot(...e)
   if(err<.000002)break
   const J=Array.from({length:7},(_,j)=>{
    let a=(16+j)*3,u=Array.from(K.xaxis.slice(a,a+3))
    return [...cross(u,sub(p,K.xanchor.subarray(a,a+3))),...u.map(x=>.2*x)]
   })
   const A=e.map((_,i)=>e.map((_,j)=>J.reduce((s,v)=>s+v[i]*v[j],i===j ? .000012 : 0)))
   const y=solve(A,e)
   J.forEach((v,j)=>{
    let k=32+2*j
    q[22+j]=Math.min(M.jnt_range[k+1],Math.max(M.jnt_range[k],q[22+j]+Math.min(.04,Math.max(-.04,dot(v,y)))))
   })
  }
 }
 const destination=i=>{
  const event=task.events[i]
  return [.498,.01+(event.column-1)*.089, (bottle?1.004:.948)+env.shelf+.036*(event.row-1)]
 }
 function plan(){
  stage=pos(cycle);peak=boost=slip=0
  const [x,y,z]=adaptive?stage:[.33,-.77+(Math.floor(cycle/3)-3.5)*.122,.918+.036*(2-cycle%3)]
  goal=destination(cycle);level=goal[2]
  const event=task.events[cycle],extra=event.clearance||0,pace=event.pace||1
  const pick=y-.13,drop=goal[1]-.13,h=Math.max(1.05,level+.026),above=Math.max(1.05,level+(bottle ? .061 : .043))
  if(z<.89||z>1.02||x<.275||x>.385||Math.abs(y+.77)>.49){finish('Outside pickup area');return}
  path=[
   ['Approach',.65+Math.abs(pick-slide)*1.35,[x,.13,1.05],open,pick],
   ['Lower',.55,[x,.13,z],open,pick],['Close',.32,[x,.13,z],close,pick],
   ['Lift',.72*pace,[x,.13,1.05+extra],close,pick],
   ['Transfer',(.72+Math.abs(drop-pick)*1.45)*pace,[.34,.13+(event.bow||0),Math.max(h,1.05+extra)],close,drop],
   ['Carry',.86*pace,[goal[0],.13,h],close,drop],
   ['Lower onto stack',.48,[goal[0],.13,level+.003],close,drop],
   ['Release',.34,[goal[0],.13,level+.003],open,drop],
   ['Withdraw',.46,[goal[0],.13,above],open,drop],
   ['Clear shelf',.66,[.34,.13,above],open,drop],['Return',.4,home,open,drop]]
  next()
 }
 function next(){
  if(!path.length){
   const p=pos(cycle),ok=Math.hypot(p[0]-goal[0],p[1]-goal[1])<.021&&Math.abs(p[2]-level)<.009
   history.push({ok,peak,p});if(!ok){finish('Missed stack');return}
   placed++;cycle++;if(cycle===task.events.length){
    const stable=history.every((_,i)=>{
     const [x,y,z]=pos(i),goal=destination(i)
     return Math.hypot(x-goal[0],y-goal[1])<.021&&Math.abs(z-goal[2])<.009&&D.xmat[9*(45+i)+8]>.97
    })
    finish(stable?'Stack complete':'Stack unstable')
   }else plan()
   return
  }
  phase=path[0][0];tick=0;origin=slide
 }
 function finish(label){phase=label;finished=true;run=false}
 // Each foot alternates between a planted stance and a swing. The lookup
 // table is a leg IK solution over lateral displacement and foot height.
 function gait(){
  if(!steps)return
  const distance=path?.length?path[0][4]-origin:0
  const n=Math.max(1,Math.ceil(Math.abs(distance)/.18)),stride=distance/n
  const u=Math.abs(distance)>.0001?(slide-origin)/stride:0
  for(let leg=0;leg<2;leg++){
   const f=Math.min(n,Math.max(0,u)),a=Math.floor(f),b=Math.min(1,Math.max(0,2*(f-a)-(leg===(distance>0?0:1)?0:1)))
   const y=16+100*stride*(a+b*b*(3-2*b)-u),z=1.6*Math.sin(Math.PI*b)**2
   const j=Math.floor(y),k=Math.floor(z),t=y-j,h=z-k
   for(let i=0;i<6;i++){
    const v=steps[leg],l=(j*3+k)*6+i
    K.qpos[7+leg*6+i]=(1-t)*((1-h)*v[l]+h*v[l+6])+t*((1-h)*v[l+18]+h*v[l+24])
   }
  }
 }
 // Segment retiming keeps the video aligned by event, not by wall-clock time.
 function referenceTime(progress){
  const e=task.events[cycle],a=e.start,b=e.release,c=task.events[cycle+1]?.start??(task.automatic?Math.min(task.duration,b+.2):46)
  const span={Approach:[a,a],Lower:[a,a],Close:[a,a],Lift:[a,a+.22*(b-a)],Transfer:[a+.22*(b-a),a+.58*(b-a)],Carry:[a+.58*(b-a),a+.84*(b-a)],'Lower onto stack':[a+.84*(b-a),b],Release:[b,b+.12*(c-b)],Withdraw:[b+.12*(c-b),b+.43*(c-b)],'Clear shelf':[b+.43*(c-b),b+.8*(c-b)],Return:[b+.8*(c-b),c]}[phase]
  return span[0]+progress*(span[1]-span[0])
 }
 const pack=v=>Array.from(v,n=>+n.toFixed(6))
 function capture(qpos,qvel){
  const loads=[0,0,0],list=D.contact
  for(let j=0;j<D.ncon;j++){
   const c=list.get(j),[a,b]=c.geom
   const i=pads.indexOf(M.geom_bodyid[a]===45+cycle?b:M.geom_bodyid[b]===45+cycle?a:-1)
   if(i>=0){
    mj.mj_contactForce(M,D,j,wrench)
    loads[i]+=wrench.GetView()[0]
   }
   c.delete()
  }
  list.delete()
  if(phase==='Lift'&&loads.filter(n=>n>.01).length>=2&&pos(cycle)[2]-stage[2]>.018)lifts.add(cycle)
  samples.push({t:elapsed*dt,sourceTime,can:cycle+1,phase,goal:pack(goal),qpos,qvel,padNormalN:pack(loads),fingerTargets:pack(D.ctrl),fingerTorques:pack(D.actuator_force),armTarget:pack(K.qpos.slice(22,29))})
 }
 function step(){
  D.qfrc_applied.fill(0)
  // Setup edits only. No can pose or force writes once Stack starts.
  if(drag&&!task.automatic&&!run&&!finished){
   const i=3*Math.floor(drag.i/3)
   for(let n=i;n<i+3;n++){
    D.qpos.set([drag.p[0],drag.p[1],.918+.036*(2-n%3),1,0,0,0],50+7*n)
    D.qvel.fill(0,49+6*n,55+6*n)
   }
  }
  const q=D.qpos,v=D.qvel
  if(run){
   let [,duration,end,width]=path[0],u=Math.min(1,(tick+1)*dt/duration),s=u*u*(3-2*u)
   sourceTime=referenceTime(u)
   slide=origin+s*(path[0][4]-origin)
   ik(start.map((x,i)=>x+s*(end[i]-x)));const g=grip+s*(width-grip)
   gait()
   // Estimate squeeze from the three proximal joint torques. The feedback
   // changes finger targets only, never the free object state.
   force=(Math.abs(D.actuator_force[1])+Math.abs(D.actuator_force[3])+Math.abs(D.actuator_force[5]))/.07
   const carrying=phase==='Lift'||phase==='Transfer'||phase==='Carry'
   if(carrying){
    const p=pos(cycle)
    slip=Math.hypot(p[0]-start[0]-s*(end[0]-start[0]),p[1]-start[1]-s*(end[1]-start[1])-slide,p[2]-start[2]-s*(end[2]-start[2]))
    boost=Math.min(.024,Math.max(-.012,boost+dt*(.003*(29-force)+Math.max(0,slip-.008)*1.5)))
    lost=slip>.033?lost+1:0
    if(lost>18){finish('Grip lost');return}
   }
   const closed=[0,-.32+boost,1.74,-.66-boost*.6,-.96,-.66-boost*.6,-.96]
   for(let j=0;j<7;j++)D.ctrl[j]=seed[29+j]*(1-g)+closed[j]*g
  }
  v.fill(0,0,28);v[1]=(seed[1]+slide-q[1])/dt;v.fill(0,35,49)
  for(let j=22;j<29;j++)v[j-1]=(K.qpos[j]-q[j])/dt
  const record=run&&(elapsed%25===0||tick===0)
  const before=record?[pack(q),pack(v)]:null
  mj.mj_step(M,D)
  if(record)capture(...before)
  if(run)elapsed++
  q.set(K.qpos.subarray(0,29));q[1]+=slide;q.set(K.qpos.subarray(36,50),36)
  if(run){
   peak=Math.max(peak,pos(cycle)[2]-stage[2])
   if(++tick*dt>=path[0][1]){
    const [,duration,end,width]=path.shift();start=end;grip=width
    if(phase==='Transfer'){
     const p=pos(cycle)
     offset=[end[0]-p[0],end[1]+slide-p[1],end[2]-p[2]]
     for(let i=0;i<4;i++){
      path[i][2][0]+=offset[0];path[i][2][1]+=offset[1]
      if(i===1||i===2)path[i][2][2]+=offset[2]
     }
    }
    if(phase==='Lift'&&peak<.035){finish('Grasp missed');return}
    next()
   }
  }
 }
 function contacts(hits=new Set()){
  const list=D.contact
  for(let i=0;i<D.ncon;i++){
   const c=list.get(i),[a,b]=c.geom,ba=M.geom_bodyid[a],bb=M.geom_bodyid[b]
   if(ba===cycle+45&&(bb>=24&&bb<=30))hits.add(bb)
   if(bb===cycle+45&&(ba>=24&&ba<=30))hits.add(ba)
   c.delete()
  }
  list.delete()
  return hits.size
 }
 reset()
 return {kinematics(){mj.mj_kinematics(M,D)},samples,lifts,env,destination,contacts,M,D,dt,step,reset,pos,forward(){mj.mj_forward(M,D)},begin(adapt=true,low=false){if(!run&&!finished){friction(low);adaptive=adapt;drag=null;run=true;plan()}},set drag(d){drag=d},get state(){return {elapsed:elapsed*dt,sourceTime,lowGrip,adaptive,cycle,phase,run,finished,placed,peak,force,slide,slip,boost,err,history}}}
}
