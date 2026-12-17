import * as T from 'three'
import {OrbitControls} from '../OrbitControls.js'
import {STLLoader} from '../STLLoader.js'
import {create} from './physics.mjs?v=3'
import {buildStore} from './store.js?v=3'
const $=id=>document.getElementById(id)
async function load(path,method){const r=await fetch(path);if(!r.ok)throw Error(path+' '+r.status);return r[method]()}
const [plan,xml,track]=await Promise.all([load('aisle.json?v=3','json'),load('aisle.xml?v=3','text'),load('stock.bin?v=3','arrayBuffer')])
const sim=await create(plan,xml,new Float32Array(track)),D=sim.D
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
buildStore(scene,bodies,plan.levels)
let playing=false,view=0,acc=0,last=performance.now(),lastSync=-Infinity
const video=$('clip'),buttons=[...document.querySelectorAll('nav button')]
function sync(){
 sim.forward()
 for(let i=1;i<bodies.length;i++){const q=D.xquat;bodies[i].position.fromArray(D.xpos,i*3);bodies[i].quaternion.set(q[4*i+1],q[4*i+2],q[4*i+3],q[4*i])}
}
function camera(v){
 view=v;buttons.forEach((b,i)=>b.classList.toggle('on',i===v));controls.enabled=v!==2
 const a=[[-1.13,1.33,1.53,.15,.02,.82],[-.26,.65,1.35,.43,.10,1.035],null,[.09,.02,2.55,.1,.02,.65]][v]
 if(a){cam.position.fromArray(a);controls.target.fromArray(a,3);controls.update()}
 resize()
}
function resize(){
 cam.aspect=canvas.clientWidth/canvas.clientHeight
 cam.fov=view===2?86:cam.aspect<1?72:view===1?36:47
 cam.updateProjectionMatrix();renderer.setSize(canvas.clientWidth,canvas.clientHeight,false)
}
new ResizeObserver(resize).observe(canvas);buttons.forEach((b,i)=>b.onclick=()=>camera(i))
function eyes(){
 const head=bodies[16],p=head.position,q=head.quaternion
 cam.position.set(.107,0,.395).applyQuaternion(q).add(p)
 cam.lookAt(.49,plan.ends.filter(t=>t<=sim.time).length*.014,.99)
}
function show(){
 const t=sim.time,n=plan.ends.filter(x=>x<=t).length
 const align=[[8.4,9.1],[17.5,17.9],[21.2,21.6],[32.55,32.88],[44.5,45.65]].some(([a,b])=>t>=a&&t<b)
 $('phase').textContent=sim.free?'MuJoCo · Free play':'RGB motion fit · '+(t>=45.6?'Final alignment':'Stack '+Math.min(5,1+Math.floor(n/5))+' of 5')
 $('action').textContent=sim.free?'Drag a can to test gravity':t<.5?'Turn to the shelf':align?'Slide the stack into line':n===24?'Finish the row':t>=plan.starts[n]?'Place can '+(n+1):'Reach into the tray'
 $('count').textContent=sim.free?'Robot paused · All cans released':n+' / 24 placed · '+sim.count+' under physics'
 $('timeline').value=t;$('clock').textContent=t.toFixed(1)+' / 46 s'
 $('release').textContent=sim.free?'Restore pose':'Release cans'
 $('status').textContent=sim.free?'Free play uses hand, can, tray and shelf collisions. Restore pose to return to the fitted path.':'RGB estimate · G1 and carried cans follow fitted paths. MuJoCo settles the stacks.'
 $('play').textContent=playing?'Ⅱ Pause':sim.free?'Restore':'▶ Play'
}
function media(force=false){
 if($('rgb').hidden){video.pause();return}
 const now=performance.now()
 if(video.readyState>=1&&(force||(!video.seeking&&now-lastSync>300&&Math.abs(video.currentTime-sim.time)>(playing ? .12 : .04)))){
  video.currentTime=sim.time
  lastSync=now
 }
 video.playbackRate=parseFloat($('speed').value)
 if(playing&&video.paused)video.play().catch(()=>{})
 else if(!playing)video.pause()
}
video.onloadedmetadata=()=>media(true)
video.onerror=()=>{$('stall').hidden=false}
if(video.error)video.onerror()
function seek(t){sim.seek(t);acc=0;sync();show();media(true)}
$('play').onclick=()=>{if(sim.free){seek(sim.time);return}if(sim.time>=46)seek(0);playing=!playing;media(true);show()}
$('reset').onclick=()=>{playing=false;seek(0)}
$('release').onclick=()=>{playing=false;if(sim.free)seek(sim.time);else{sim.release();media();show()}}
$('source').onclick=()=>{$('rgb').hidden=!$('rgb').hidden;$('source').classList.toggle('on',!$('rgb').hidden);media(true)}
$('timeline').oninput=()=>seek(+$('timeline').value)
$('speed').onchange=()=>media(true)
plan.starts.forEach((t,i)=>$('tasks').add(new Option('Stack '+(1+Math.floor(i/5))+' · Can '+(i+1),t)))
$('tasks').onchange=()=>{if($('tasks').value!=='')seek(Math.max(0,+$('tasks').value-.18));$('tasks').value=''}
const ray=new T.Raycaster(),plane=new T.Plane(new T.Vector3(0,0,1),0),point=new T.Vector3()
let drag
function cast(e){const r=canvas.getBoundingClientRect();ray.setFromCamera(new T.Vector2(2*(e.clientX-r.left)/r.width-1,1-2*(e.clientY-r.top)/r.height),cam)}
canvas.addEventListener('pointerdown',e=>{
 if(!sim.free)return
 cast(e);const hit=ray.intersectObjects(bodies.slice(45,69),true)[0];if(!hit)return
 e.stopImmediatePropagation();canvas.setPointerCapture(e.pointerId);controls.enabled=false
 const p=hit.object.parent;drag={i:p.userData.can,p:p.position.toArray()};drag.p[2]+=.08;plane.constant=-drag.p[2];sim.drag=drag
},true)
canvas.onpointermove=e=>{if(drag){cast(e);if(ray.ray.intersectPlane(plane,point))drag.p=point.toArray()}}
canvas.onpointerup=canvas.onpointercancel=()=>{if(drag){drag=sim.drag=null;controls.enabled=view!==2}}
const query=new URLSearchParams(location.search)
seek(Number(query.get('t'))||0);camera(Math.max(0,Math.min(3,parseInt(query.get('view'),10)||0)))
$('loading').hidden=true;window.lab={sim,bodies,cam,seek,plan}
function loop(now){
 if(playing||sim.free){
  acc+=Math.min(.2,(now-last)/1000)*(sim.free?1:parseFloat($('speed').value))
  while(acc>=sim.dt){sim.step();acc-=sim.dt}
  if(sim.time>=46)playing=false
  sync();show();if(!sim.free)media()
 }
 last=now;if(view===2)eyes();else controls.update();renderer.render(scene,cam);requestAnimationFrame(loop)
}
requestAnimationFrame(loop)
