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
export async function build(xml,seed){
 const mj=await load(),M=mj.MjModel.from_xml_string(xml),D=new mj.MjData(M),K=new mj.MjData(M),dt=M.opt.timestep
 const home=[.359,.13,1.08],goal=[.484,.14],open=.059,close=.034
 // Robot pose is prescribed through IK. Only the two jaw joints use position
 // actuators. The three free cans start at qpos 45 and are never pose-driven.
 const pos=i=>Array.from(D.qpos.slice(45+7*i,48+7*i))
 let adaptive=true,phase,cycle,tick,path,start,peak,drag,grip,err,finished,placed,history,run,stage
 function reset(){
  mj.mj_resetData(M,D);D.qpos.set(seed);K.qpos.set(seed);D.ctrl.fill(open)
  mj.mj_forward(M,D);phase='Ready';cycle=tick=peak=err=placed=0;run=finished=false;drag=null;history=[];start=home;grip=open
 }
 function ik(target){
  const q=K.qpos
  for(let it=0;it<5;it++){
   mj.mj_kinematics(M,K);mj.mj_comPos(M,K)
   const r=K.xmat.subarray(207,216),p=Array.from(K.xpos.slice(69,72),(x,i)=>x+.139*r[i*3])
   const e=[...sub(target,p),.1*(r[5]-r[7]),.1*(r[6]-r[2]),.1*(r[1]-r[3])]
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
 function plan(){
  const p=adaptive?pos(cycle):[.359,-.04+.17*cycle,.938],z=1.028+.036*placed,h=z+.026
  peak=0;stage=pos(cycle)
  if(p[2]<.90||p[2]> .97||p[0]<.28||p[0]>.415||Math.abs(p[1]-.13)>.26){finish('Outside pickup area');return}
  path=[['Approach',.85,[p[0],p[1],1.052],open],['Lower',.55,p,open],['Close',.32,p,close],
   ['Lift',.78,[p[0],p[1],h],close],['Carry',1.05,[...goal,h],close],['Lower onto stack',.45,[...goal,z+.0015],close],
   ['Release',.34,[...goal,z+.0015],open],['Withdraw',.46,[...goal,h],open],['Return',.78,home,open]]
  next()
 }
 function next(){
  if(!path.length){
   const p=pos(cycle),ok=Math.hypot(p[0]-goal[0],p[1]-goal[1])<.021&&Math.abs(p[2]-1.028-.036*placed)<.009
   history.push({ok,peak,p});if(!ok){finish('Missed stack');return}
   placed++;cycle++;if(cycle===3){
    const stable=history.every((_,i)=>{
     const [x,y,z]=pos(i)
     return Math.hypot(x-goal[0],y-goal[1])<.021&&Math.abs(z-1.028-.036*i)<.009&&D.xmat[9*(40+i)+8]>.97
    })
    finish(stable?'Stack complete':'Stack unstable')
   }else plan()
   return
  }
  phase=path[0][0];tick=0
 }
 function finish(label){phase=label;finished=true;run=false}
 function step(){
  D.qfrc_applied.fill(0)
  if(drag){
   for(let j=0;j<2;j++){
    const v=44+6*drag.i+j
    D.qfrc_applied[v]=.09*Math.max(-20,Math.min(20,4800*(drag.p[j]-pos(drag.i)[j])-128*D.qvel[v]))
   }
  }
  const q=D.qpos,v=D.qvel
  if(run){
   let [,duration,end,width]=path[0],u=Math.min(1,(tick+1)*dt/duration),s=u*u*(3-2*u)
   ik(start.map((x,i)=>x+s*(end[i]-x)));D.ctrl.fill(grip+s*(width-grip))
  }
  v.fill(0,0,28);v.fill(0,30,44)
  for(let j=22;j<29;j++)v[j-1]=(K.qpos[j]-q[j])/dt
  mj.mj_step(M,D)
  q.set(K.qpos.subarray(0,29));q.set(K.qpos.subarray(31,45),31)
  if(run){
   peak=Math.max(peak,pos(cycle)[2]-stage[2])
   if(++tick*dt>=path[0][1]){
    const [,duration,end,width]=path.shift();start=end;grip=width
    if(phase==='Lift'&&peak<.065){finish('Grasp missed');return}
    next()
   }
  }
 }
 function contacts(){
  const hits=new Set(),list=D.contact
  for(let i=0;i<D.ncon;i++){
   const c=list.get(i),[a,b]=c.geom,ba=M.geom_bodyid[a],bb=M.geom_bodyid[b]
   if(ba===cycle+40&&(bb===24||bb===25))hits.add(bb)
   if(bb===cycle+40&&(ba===24||ba===25))hits.add(ba)
   c.delete()
  }
  list.delete()
  return hits.size
 }
 reset()
 return {contacts,M,D,dt,step,reset,pos,forward(){mj.mj_forward(M,D)},begin(adapt=true){adaptive=adapt;if(!run&&!finished){run=true;plan()}},set drag(d){drag=d},get state(){return {cycle,phase,run,finished,placed,peak,err,history}}}
}
