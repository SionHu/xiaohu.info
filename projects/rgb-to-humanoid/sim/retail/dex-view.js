import * as T from 'three'
import {OrbitControls} from '../OrbitControls.js'
import {STLLoader} from '../STLLoader.js'
import {build} from './dex.mjs?v=7'
import {scenario} from './scenario.mjs'
import {exportEpisode} from './episode.mjs?v=7'
import {showReference} from './reference.mjs'
import {buildStore} from './store.js?v=3'
const $=id=>document.getElementById(id)
async function load(path,method){const r=await fetch(path);if(!r.ok)throw Error(path+' '+r.status);return r[method]()}
const params=new URLSearchParams(location.search),mode=params.get('mode')
const example=mode==='bottle'
const imported=example?{task:await load('./bottle.json','json')}:mode==='local'&&parent!==window?parent.localDemo:null
if(mode==='local'&&!imported)throw Error('Reopen the video from Import in the dashboard.')
const task=imported?.task||await load('task.json','json')
if(!imported&&mode!=='reference')$('clip').src='./stocking.mp4'
if(imported){
 document.querySelector('header').hidden=true
 document.body.style.gridTemplateRows='1fr auto'
 if(!example)$('clip').src=imported.url
 else{
  $('clip').hidden=true
  $('videoBox').insertAdjacentHTML('afterbegin','<svg viewBox="0 0 320 180" style="display:block;background:#11293e;width:100%"><text x="12" y="21" fill="white" font-size="12">Bottle · image trajectory</text><polyline id="line" fill="none" stroke="#fcb738" stroke-width="3"/><circle id="dot" r="6" fill="#45efb0"/></svg><a target="_blank" rel="noopener" style="color:white;padding-left:10px" href="https://www.youtube.com/watch?v=b1IhdfmMsgs&amp;t=93s">View recording ↗</a>')
  $('line').setAttribute('points',task.events[0].points.map(b=>[320*b.x,180*b.y].join(',')).join(' '))
  $('rgb').textContent='Hide track'
 }
 $('mode').querySelector('[value=fixed]').remove()
 $('shift').hidden=true
}
const general=mode==='generalize',env=scenario(general?(Number(params.get('seed'))>>>0||42):0)
$(general?'genTab':mode==='reference'?'refTab':'execTab').className='current'
if(mode==='reference')showReference(task)
else{
if(general){
 $('variations').hidden=false
 $('params').textContent='Seed '+env.seed+' · '+(env.mass*1000).toFixed(1)+' g per can · Pad friction '+env.friction.toFixed(2)+' · Shelf Δ '+(env.shelf*1000).toFixed(1)+' mm · 8 shuffled stacks'
 $('shuffle').href='./?mode=generalize&seed='+crypto.getRandomValues(new Uint32Array(1))[0]
}
const [plan,xml,seed,steps]=await Promise.all([load('aisle.json?v=3','json'),load('dex.xml','text'),load('dex.json','json'),load('steps.json','json')])
const sim=await build(xml,seed,steps,task,env),D=sim.D
T.Object3D.DEFAULT_UP.set(0,0,1)
const scene=new T.Scene(),cam=new T.PerspectiveCamera(45,1,.01,15),canvas=document.querySelector('canvas')
const renderer=new T.WebGLRenderer({canvas,antialias:true}),controls=new OrbitControls(cam,canvas)
renderer.setPixelRatio(Math.min(devicePixelRatio,1.7));renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap
scene.background=new T.Color(0xe6eaf0);scene.fog=new T.Fog(0xe6eaf0,2.9,5.8)
const sun=new T.DirectionalLight(0xffeed9,2.1);sun.position.set(-1.3,.45,3.1);sun.castShadow=true
Object.assign(sun.shadow.camera,{left:-1.6,right:1.6,top:1.6,bottom:-1.6,near:.1,far:7});sun.shadow.mapSize.set(2048,2048);sun.shadow.normalBias=.001
scene.add(sun,new T.HemisphereLight(0xfffaff,0xc6cbd6,1.85))
const bodies=Array.from({length:sim.M.nbody},()=>{const g=new T.Group();scene.add(g);return g})
const stl=new STLLoader()
await Promise.all(plan.visual.map(async ([id,file,pos,v,color])=>{
 const geo=await stl.loadAsync('../meshes/'+file)
 const mesh=new T.Mesh(geo,new T.MeshStandardMaterial({color:color||(v>.4?0xb4c0cf:0x222936),metalness:.34,roughness:.4}))
 mesh.position.fromArray(pos);mesh.castShadow=mesh.receiveShadow=true;bodies[id].add(mesh)
 if(file==="head_link.STL"){const visor=new T.Mesh(new T.SphereGeometry(1,32,20),new T.MeshStandardMaterial({color:0x101a27}));visor.position.set(.016,0,.378);visor.scale.set(.043,.050,.055);bodies[id].add(visor)}
}))
const pads=[26,28,30].map(i=>{
 const g=sim.M.body_geomadr[i],pad=new T.Mesh(new T.SphereGeometry(sim.M.geom_size[3*g],24,16),new T.MeshStandardMaterial({color:0x182938}))
 pad.position.fromArray(sim.M.geom_pos,g*3);bodies[i].add(pad)
 return {i,pad}
})
const rack=new T.Group();scene.add(rack);rack.position.z=-.08+env.shelf
buildStore(rack,Array.from({length:70},(_,i)=>bodies[i]||new T.Group()),plan.levels.map((z,i)=>i>=5?z+.095:z))
if(task.shape==='bottle'){
 for(const group of bodies.slice(45)){
  group.clear()
  const part=(r,h,z,color)=>{
   const m=new T.Mesh(new T.CylinderGeometry(r,r,h,36).rotateX(Math.PI/2),new T.MeshStandardMaterial({color,roughness:.32}))
   m.position.z=z;m.castShadow=true;group.add(m)
  }
  part(.034,.094,-.027,0x521c54);part(.016,.024,.032,0x39193b)
  part(.0342,.016,-.012,0x9a236e);part(.0343,.005,-.003,0xf9c936)
  part(.0162,.009,.0395,0x291531)
 }
}
function box(parent,p,size,color){
 const o=new T.Mesh(new T.BoxGeometry(...size),new T.MeshStandardMaterial({color,metalness:.26,roughness:.58}))
 o.position.fromArray(p);o.castShadow=o.receiveShadow=true;parent.add(o);return o
}
box(scene,[.327,-.77,.888],[.198,1.04,.024],0x566578)
for(const y of [-1.245,-.295])box(scene,[.327,y,.438],[.13,.029,.876],0x667384)
const ring=new T.Mesh(new T.RingGeometry(.036,.039,64),new T.MeshBasicMaterial({color:0x21a98b,side:T.DoubleSide}))
ring.position.set(.498,.01,.9305+env.shelf);scene.add(ring)
const marker=ring.clone();marker.material=ring.material.clone();marker.material.color.setHex(0xffb834);scene.add(marker)
let follow=0
const views=[[.04,-.45,1.32,.36,.13,.997],[-1.14,-1.58,1.52,.20,-.40,.76],[.33,-.77,2.27,.331,-.77,.90]]
const buttons=[...document.querySelectorAll('nav button')]
let view=0,paused=false,drag=null,nudge=0,last=performance.now(),acc=0
function camera(i){
 follow=0;view=i;buttons.forEach((b,j)=>b.classList.toggle('active',i===j))
 cam.position.fromArray(views[i]);controls.target.fromArray(views[i],3)
 cam.up.set(0,0,1);if(i===2)cam.up.set(1,0,0)
 controls.update();resize()
}
function resize(){
 cam.aspect=canvas.clientWidth/canvas.clientHeight;cam.fov=cam.aspect<1?64:view===0?39:48
 cam.updateProjectionMatrix();renderer.setSize(canvas.clientWidth,canvas.clientHeight,false)
}
buttons.forEach((b,i)=>b.onclick=()=>camera(i));new ResizeObserver(resize).observe(canvas)
let exporting=false
const clip=$('clip')
$('rgb').onclick=()=>{$('videoBox').hidden=!$('videoBox').hidden;$('rgb').textContent=$('videoBox').hidden?example?'Show track':'Show RGB':example?'Hide track':'Hide RGB'}
$('save').onclick=async()=>{
 exporting=true;$('save').disabled=$('go').disabled=$('reset').disabled=true
 try{await exportEpisode({sim,task,scene,renderer,bodies,pads,marker,ring,button:$('save')})}
 catch(e){console.error(e);alert('Export failed. '+e.message)}
 finally{exporting=false;$('reset').disabled=false;$('save').textContent='Export episode'}
}
function render(){
 sim.forward()
 bodies.forEach((b,i)=>{b.position.fromArray(D.xpos,3*i);b.quaternion.set(D.xquat[4*i+1],D.xquat[4*i+2],D.xquat[4*i+3],D.xquat[4*i])})
 const {run,finished,cycle,phase,placed,peak}=sim.state
 marker.visible=!imported&&!run&&!finished
 const touching=new Set()
 sim.contacts(touching)
 for(const {i,pad} of pads)pad.material.color.setHex(touching.has(i)?0x00ed98:0x1e3348)
 const p=sim.pos(0)
 marker.position.set(p[0],p[1],1.009)
 const e=task.events[Math.min(cycle,task.events.length-1)]
 ring.position.y=sim.destination(e.id-1)[1]
 const t=sim.state.sourceTime||(imported?e.start:0)
 if(example){
  const b=e.points.reduce((a,b)=>Math.abs(b.t-t)<Math.abs(a.t-t)?b:a)
  $('dot').setAttribute('cx',320*b.x);$('dot').setAttribute('cy',180*b.y)
 }
 if(!example&&!$('videoBox').hidden&&clip.readyState&&!clip.seeking&&Math.abs(clip.currentTime-t)>.045)clip.currentTime=Math.min((task.duration||46)-.02,t)
 $('event').textContent=(example?'Track ':'RGB ')+t.toFixed(1)+' s · Stack '+e.column+' · Level '+e.row
 $('save').disabled=phase!=='Stack complete'||sim.lifts.size!==task.events.length
 if(view===0){
  const dy=sim.state.slide-follow;controls.target.y+=dy;cam.position.y+=dy;follow+=dy
 }
 $('reading').textContent=run?'Estimated squeeze ≈ '+sim.state.force.toFixed(1)+' N · Offset '+(sim.state.slip*1000).toFixed(1)+' mm':'Seven driven joints · Three fingertip pads'
 $('progress').textContent=placed+' / '+task.events.length+' placed · '+(run?'Item '+(cycle+1):'MuJoCo contacts')
 $('phase').textContent=paused?'Paused':imported&&phase==='Stack complete'?'Transfer complete':phase
 $('metric').textContent=run||finished?'Pads touching '+touching.size+' / 3 · Peak lift '+(peak*100).toFixed(1)+' cm':'First stack moved '+(100*Math.hypot(p[0]-.33,p[1]+1.197)).toFixed(1)+' cm'
 $('go').textContent=finished?'Reset trial':run?paused?'▶ Resume':'Ⅱ Pause':'▶ Stack'
 $('go').disabled=!!drag||nudge>0
 $('shift').disabled=run||finished||nudge>0||!!drag
 $('mode').disabled=run||finished
 $('hint').textContent=finished?(phase==='Stack complete'?'All '+task.events.length+' placements completed. Reset to try another layout.':'The controller stopped. Reset and try a different offset or targeting mode.'):run?'The G1 arm follows inverse kinematics. Green pads indicate contact with the active can. Friction carries the load.':'Drag a supply stack or shift the first stack. Live targeting reads each position once per reach. Fixed targeting ignores changes.'
 if(imported&&!run&&!finished){
  $('metric').textContent=task.shape==='bottle'?'Bottle proxy · 68 × 118 mm':'Standard cylinder proxy'
  $('go').textContent='▶ Execute'
  $('hint').textContent=example?'Automatic detection · 1 candidate transfer in 34 s. No hand confirmation. Shelf position and bottle dimensions are estimates.':'Estimated shelf transfers. Image motion sets targets and timing. Product dimensions are assumed.'
 }
 if(imported&&finished&&phase==='Stack complete')$('hint').textContent='Transfer test completed. Export records the physical result and the source estimates.'
 controls.update();renderer.render(scene,cam)
}
function reset(){sim.drag=drag=null;paused=false;nudge=acc=0;controls.enabled=true;sim.reset()}
$('reset').onclick=reset
$('go').onclick=()=>{if(sim.state.finished)reset();else if(sim.state.run)paused=!paused;else sim.begin($('mode').value!=='fixed',$('mode').value==='slick')}
$('shift').onclick=()=>{
 const p=sim.pos(0);p[1]=p[1]>-1.18?-1.197:-1.167;sim.drag={i:0,p};nudge=.52
}
const ray=new T.Raycaster(),plane=new T.Plane(new T.Vector3(0,0,1),-.99),point=new T.Vector3()
function cast(e){const r=canvas.getBoundingClientRect();ray.setFromCamera(new T.Vector2(2*(e.clientX-r.left)/r.width-1,1-2*(e.clientY-r.top)/r.height),cam)}
canvas.addEventListener('pointerdown',e=>{
 if(imported||sim.state.run||sim.state.finished||nudge||drag)return
 cast(e);const hit=ray.intersectObjects(bodies.slice(45),true)[0];if(!hit)return
 e.stopImmediatePropagation();canvas.setPointerCapture(e.pointerId);controls.enabled=false
 const i=hit.object.parent.userData.can
 ray.ray.intersectPlane(plane,point)
 drag={i,p:sim.pos(i),offset:bodies[45+i].position.clone().sub(point)};sim.drag=drag
},true)
canvas.onpointermove=e=>{
 if(!drag)return;cast(e)
 if(ray.ray.intersectPlane(plane,point)){
  point.add(drag.offset)
  const center=-1.197+Math.floor(drag.i/3)*.122
  drag.p=[Math.max(.298,Math.min(.362,point.x)),Math.max(center-.032,Math.min(center+.032,point.y))]
  if(bodies.slice(45).some((b,i)=>Math.floor(i/3)!==Math.floor(drag.i/3)&&Math.hypot(b.position.x-drag.p[0],b.position.y-drag.p[1])<.071))drag.p=sim.pos(drag.i)
 }
}
canvas.onlostpointercapture=canvas.onpointerup=canvas.onpointercancel=()=>{if(drag){sim.drag=drag=null;controls.enabled=true}}
function loop(now){
 if(exporting){last=now;requestAnimationFrame(loop);return}
 if(!paused&&!sim.state.finished){
  acc+=Math.min(.08,(now-last)/1000)*Number($('speed').value)
  while(acc>=sim.dt&&!sim.state.finished){
   if(nudge>0&&(nudge-=sim.dt)<=0){sim.drag=null;nudge=0}
   sim.step();acc-=sim.dt
  }
 }
 last=now;render();requestAnimationFrame(loop)
}
camera(0);$('loading').hidden=true;window.trial=sim;requestAnimationFrame(loop)

}
