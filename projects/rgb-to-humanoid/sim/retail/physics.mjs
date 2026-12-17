import load from '../mujoco.js'
export async function create(plan,xml,track){
 const mj=await load(),M=mj.MjModel.from_xml_string(xml),D=new mj.MjData(M)
 const N=plan.ends.length,poses=new Float64Array(plan.stride),dt=M.opt.timestep
 let tick=0,free=false,drag=null
 const live=new Set(), releases=[9.12,17.8,21.58,32.84,45.60]
 function sample(t){
  const f=Math.min(t*plan.fps,track.length/plan.stride-1),i=Math.min(Math.floor(f),track.length/plan.stride-2),a=f-i
  for(let j=0;j<poses.length;j++){const k=i*plan.stride+j;poses[j]=track[k]+a*(track[k+plan.stride]-track[k])}
  D.qpos.set(poses.subarray(0,50));D.qvel.fill(0,0,49)
  D.mocap_pos.set(poses.subarray(50,53));D.mocap_quat.set([Math.cos(poses[53]/2),0,0,Math.sin(poses[53]/2)])
 }
 function setCan(i){
  const k=54+3*i
  D.qpos.set([poses[k],poses[k+1],poses[k+2],1,0,0,0],50+i*7)
  D.qvel.fill(0,49+6*i,55+6*i)
 }
 function support(i,enabled){
  const g=M.body_geomadr[i+45]
  M.geom_contype[g]=enabled?1:0
  M.geom_conaffinity[g]=enabled?7:0
 }
 function update(){
  sample(tick*dt)
  for(let i=0;i<N;i++){
   if(live.has(i))continue
   setCan(i)
   if(free||tick*dt>=Math.max(plan.ends[i],releases[Math.floor(i/5)])){support(i,true);live.add(i)}
  }
 }
 function seek(t){
  free=false;drag=null;live.clear();tick=Math.round(Math.max(0,Math.min(plan.duration,t))/dt)
  mj.mj_resetData(M,D)
  for(let i=0;i<N;i++)support(i,false)
  update();mj.mj_forward(M,D)
 }
 function step(){
  if(!free&&tick*dt>=plan.duration)return
  D.qfrc_applied.fill(0)
  if(drag){
   for(let j=0;j<3;j++){
    const k=49+drag.i*6+j
    D.qfrc_applied[k]=.09*(72*(Math.max(-.9,Math.min(.9,25*(drag.p[j]-D.qpos[50+drag.i*7+j])))-D.qvel[k])+(j===2?9.81:0))
   }
  }
  mj.mj_step(M,D)
  if(!free)tick++
  update()
 }
 seek(0)
 return {M,D,step,seek,dt,get time(){return tick*dt},get free(){return free},release(){free=true;update()},set drag(v){drag=v},get count(){return live.size},forward(){mj.mj_forward(M,D)}}
}
