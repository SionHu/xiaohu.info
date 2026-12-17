import * as T from 'three'
import {adaptProps} from './tracks.mjs'

// Render sparse observations from saved poses, independent of the spectator camera.
export async function exportEpisode({sim,task,scene,renderer,bodies,pads,marker,ring,button}){
 const data=sim.samples,frames=[],w=256,h=192
 const camera=new T.PerspectiveCamera(88,w/h,.015,12)
 const rt=new T.WebGLRenderTarget(w,h,{colorSpace:T.SRGBColorSpace})
 const pixels=new Uint8Array(w*h*4),out=document.createElement('canvas')
 out.width=w;out.height=h
 const ctx=out.getContext('2d'),image=ctx.createImageData(w,h)
 const save=sim.D.qpos.slice(),visible=[marker.visible,ring.visible]
 const targets=['Lower','Close','Lift','Transfer','Carry','Lower onto stack','Release','Withdraw']
 let selected=[]
 for(let i=0;i<data.length;i++){
  if(!targets.includes(data[i].phase))continue
  if(i===0||data[i-1].phase!==data[i].phase)selected.push(i)
  if(data[i].phase==='Lift'&&data[i+1]?.phase!=='Lift')selected.push(i)
 }
 try{
  marker.visible=ring.visible=false
  for(const {pad} of pads)pad.material.color.setHex(0x1e3348)
  for(const i of selected){
   sim.D.qpos.set(data[i].qpos);sim.kinematics()
   bodies.forEach((b,j)=>{
    const q=sim.D.xquat
    b.position.fromArray(sim.D.xpos,3*j);b.quaternion.set(q[4*j+1],q[4*j+2],q[4*j+3],q[4*j])
   })
   const head=bodies[16]
   camera.position.set(.111,0,.385).applyQuaternion(head.quaternion).add(head.position)
   camera.up.set(0,0,1).applyQuaternion(head.quaternion)
   camera.lookAt(new T.Vector3(1,0,-.7).applyQuaternion(head.quaternion).add(camera.position))
   renderer.setRenderTarget(rt);renderer.render(scene,camera)
   renderer.readRenderTargetPixels(rt,0,0,w,h,pixels)
   renderer.setRenderTarget(null)
   for(let j=0;j<h;j++)image.data.set(pixels.subarray((h-j-1)*w*4,(h-j)*w*4),j*w*4)
   ctx.putImageData(image,0,0)
   frames.push({sample:i,worldFromCamera:camera.matrixWorld.toArray(),jpeg:out.toDataURL('image/jpeg',.84)})
   if(frames.length%8===0){button.textContent='Rendering '+frames.length+' / '+selected.length;await new Promise(requestAnimationFrame)}
  }
 }finally{
  renderer.setRenderTarget(null);rt.dispose();sim.D.qpos.set(save);sim.forward()
  ;[marker.visible,ring.visible]=visible
 }
 const log={version:1,customMJCF:task.automatic?adaptProps(await (await fetch('./dex.xml')).text(),task):undefined,task,scenario:sim.env,targeting:sim.state.adaptive?'simulator positions':'fixed',
  outcome:sim.state.phase,placements:sim.state.history,model:new URL('dex.xml',location.href).href,
  conventions:{time:'seconds. 500 Hz physics, 20 Hz samples plus phase boundaries. sourceTime is event-retimed clip time.',
   qpos:'MuJoCo order. First 50 robot, then free objects with xyz in metres and quaternion wxyz. See dex.xml for joint names.',
   qvel:'MuJoCo order, metres and radians per second',armTarget:'7 left arm joint angles from kinematic IK, radians',fingerTargets:'7 Dex3 actuator position commands, radians',fingerTorques:'MuJoCo actuator forces in Nm',padNormalN:'Normal contact force against active can, N, thumb / middle / index',images:'Simulated head camera, 256 x 192, vertical FOV 88 degrees. Column-major Three.js worldFromCamera, forward -Z. sample indexes samples from 0.'},
  samples:data,images:frames}
 const link=document.createElement('a')
 link.download='stocking-dex3-'+sim.env.seed+'.json'
 link.href=URL.createObjectURL(new Blob([JSON.stringify(log)],{type:'application/json'}))
 link.click();setTimeout(()=>URL.revokeObjectURL(link.href),60000)
}
