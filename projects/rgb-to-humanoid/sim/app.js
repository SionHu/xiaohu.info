import * as T from 'three'
import {OrbitControls} from './OrbitControls.js'
import {STLLoader} from './STLLoader.js'
import {create} from './engine.mjs?v=3'
const $=s=>document.querySelector(s),ui=Object.fromEntries([...document.querySelectorAll('[id]')].map(x=>[x.id,x]))
window.addEventListener('error',e=>ui.load.textContent=e.message)
window.addEventListener('unhandledrejection',e=>ui.load.textContent=String(e.reason))
const params=new URLSearchParams(location.search)
const episode=['desk','cartons','birdhouse'].includes(params.get('scene'))?params.get('scene'):''
ui.episode.value=episode
const model=['dex1','brainco'].includes(params.get('hand'))?params.get('hand'):'dex3'
ui.hand.value=model
const kuka=params.get('robot')==='kuka'
ui.embodiment.value=kuka?'kuka':'g1'
const alt=model!=='dex3'
const variant=kuka?'kuka-'+model:model
ui.csv.hidden=kuka||Boolean(episode)
if(!kuka)ui.csv.href=alt?'../G1-'+model+'.csv':'../G1-motion.csv'
async function asset(file,format){
 const response=await fetch(file)
 if(!response.ok)throw Error('Could not load '+file+' ('+response.status+')')
 return response[format]()
}
const prefix='episodes/'+episode+'/'+variant
const [xml,plan,buf]=await Promise.all([
 asset(episode?prefix+'.xml':alt||kuka?variant+'.xml':'scene.xml','text'),
 asset(episode?prefix+'.json':alt||kuka?variant+'.json':'plan.json','json'),
 asset(episode?prefix+'.bin':alt||kuka?variant+'.bin':'motion.bin','arrayBuffer')
])
const sim=await create(xml,plan,new Float32Array(buf)), {D}=sim
T.Object3D.DEFAULT_UP.set(0,0,1)
const canvas=$('canvas'),renderer=new T.WebGLRenderer({canvas,antialias:true}),scene=new T.Scene(),cam=new T.PerspectiveCamera(37,1,.01,30),controls=new OrbitControls(cam,canvas)
renderer.setPixelRatio(Math.min(1.6,devicePixelRatio));renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFShadowMap
scene.background=new T.Color(0xe6ecf3);scene.fog=new T.Fog(0xe6ecf3,2.9,7)
const sun=new T.DirectionalLight(0xffedd9,2.45);sun.position.set(1.6,-1.3,3.8);sun.castShadow=true
Object.assign(sun.shadow.camera,{left:-1.3,right:1.3,top:1.3,bottom:-1.3,near:.1,far:7});sun.shadow.mapSize.set(2048,2048);sun.shadow.normalBias=.0015
scene.add(sun,new T.HemisphereLight(0xf7fbff,0xdddeed,1.9))
const rim=new T.DirectionalLight(0xc6deff,1.3);rim.position.set(-1,1,1);scene.add(rim)
function mesh(parent,geo,color,pos=[0,0,0]){
 const o=new T.Mesh(geo,(Array.isArray(color)||color?.isMaterial)?color:new T.MeshStandardMaterial({color,roughness:.58}));o.position.set(...pos);o.castShadow=o.receiveShadow=true;parent.add(o);return o
}
function box(p,sz,c,...v){return mesh(p,new T.BoxGeometry(...sz),c,v)}
function cyl(p,r,h,c,z=0,x=0,y=0){return mesh(p,new T.CylinderGeometry(r,r,h,48).rotateX(Math.PI/2),c,[x,y,z])}
function paint(draw,w=512,h=512){
 const c=document.createElement('canvas');c.width=w;c.height=h;draw(c.getContext('2d'))
 const tex=new T.CanvasTexture(c);tex.colorSpace=T.SRGBColorSpace;tex.anisotropy=8
 return new T.MeshStandardMaterial({map:tex})
}
const wood=paint(c=>{
 c.fillStyle='#c68c59';c.fillRect(0,0,512,512)
 for(let i=0;i<1200;i++){c.strokeStyle=i%2?'#61321814':'#ffedbd1f';c.beginPath();const x=Math.random()*512;c.moveTo(x,0);c.bezierCurveTo(x+8,140,x-6,300,x+2,512);c.stroke()}
})
box(scene,[20,20,.03],0xcfd9e4,0,0,-.015)
const grid=new T.GridHelper(10,100,0xb0bece,0xc1ccda);grid.rotation.x=Math.PI/2;grid.position.z=.0002;scene.add(grid)
if(plan.supports){
 for(const {center:[x,y,z],size,radius,height} of plan.supports){
  if(radius){
   cyl(scene,radius,height,wood,z,x,y)
   cyl(scene,.036,z,0x3b4550,z/2,x,y)
  }else{
   box(scene,size,wood,x,y,z)
   for(const dx of [-1,1])for(const dy of [-1,1])
    box(scene,[.033,.033,z],0x343c48,x+dx*(size[0]/2-.028),y+dy*(size[1]/2-.028),z/2)
  }
 }
}else{
box(scene,[.36,.64,.03],wood,.34,0,.745)
for(let x of [.195,.485])for(let y of [-.29,.29])box(scene,[.029,.029,.74],0x343c48,x,y,.36)
for(let z of [.75,.98,.18])box(scene,[.248,.274,.02],wood,.344,-.495,z)
for(const [x,y,slope] of await fetch('rack.json').then(r=>r.json())){
 const support=box(scene,[.018,.018,1.08*Math.hypot(1,slope)],0x815031,x+.54*slope,y,.54)
 support.rotation.y=Math.atan(slope)
}
}
const bodies=Array.from({length:sim.M.nbody},()=>{const g=new T.Group();scene.add(g);return g})
const loader=new STLLoader()
await Promise.all(plan.visual.map(async ([id,file,pos,v,color])=>{
 let geo=await loader.loadAsync('meshes/'+file)
 let mat=new T.MeshStandardMaterial({color:color||(v>.4?0xb8c3d1:0x242c39),metalness:.36,roughness:.37})
 mesh(bodies[id],geo,mat,pos);if(file==="head_link.STL"){const visor=mesh(bodies[id],new T.SphereGeometry(1,32,20),0x101a27,[.016,0,.378]);visor.scale.set(.043,.050,.055)}
}))
if(kuka){
 const base=bodies[1]
 box(base,[.62,.53,.19],0x313740,0,0,-.025)
 box(base,[.59,.50,.045],0xef6e1b,0,0,.09)
 box(base,[.26,.50,.16],0x474e55,.025,0,.19)
 for(const x of [-.21,.21])for(const y of [-.248,.248]){
  const wheel=cyl(base,.085,.05,0x191e23,-.065)
  wheel.rotation.x=Math.PI/2
  wheel.position.x=x
  wheel.position.y=y
 }
 document.querySelector('nav button:nth-child(5)').textContent='Base view'
}
const props=bodies.slice(sim.prop,sim.prop+plan.names.length),colors=['#bf2037','#28704a','#ed862e','#c31c48']
function label(i,wrap=false){
 return paint(c=>{
 const n=wrap?3:1,w=512/n
 for(let j=0;j<n;j++){
 c.save();c.translate(w*j,0);c.scale(w/256,1);c.fillStyle=colors[i];c.fillRect(0,0,257,512)
 c.fillStyle=['#286746','#ffe496','#ffe39e','#fff8e6'][i];c.fillRect(0,117,257,179)
 c.fillStyle=i===0?'white':'#273b37';c.textAlign='center';c.font='bold 53px Georgia';c.fillText(['Tomato','Grated','Orange','Milk'][i],128,191,234);c.font='bold 39px Georgia';c.fillText(['Sauce','Parmesan','Juice','Whole'][i],128,251,236)
 c.fillStyle='#fff0c4';c.font='bold 21px Arial';c.fillText('FARM  •  FRESH',128,74)
 c.fillStyle=['#fa4b39','#f9d36a','#ffb019','#fffdf0'][i];c.beginPath();c.arc(128,385,69,0,7);c.fill();c.fillStyle='#48874a';c.beginPath();c.ellipse(157,314,32,12,-.47,0,7);c.fill();c.restore()
 }
 })
}
for(let i=0;i<props.length;i++){
 const p=props[i];p.userData.index=i
 if(plan.objects){
  const {name,shape,size:[x,y,z],color}=plan.objects[i]
  if(shape==='mug'||shape==='cylinder'){
   cyl(p,x/2,z,color)
   cyl(p,x*.51,.005,shape==='mug'?0xd7d3c7:0xd8bd40,z/2)
   if(shape==='mug')mesh(p,new T.TorusGeometry(.025,.005,8,28).rotateX(Math.PI/2),color,[0,x/2+.012,0])
  }else if(shape==='house'){
   box(p,[x,y,z*.72],color,0,0,-z*.14)
   for(const side of [-1,1])box(p,[x*.8,y*1.05,.012],0x237dad,side*x*.23,0,z*.39).rotation.y=side*.49
   mesh(p,new T.CircleGeometry(.019,24).rotateY(Math.PI/2),0x68413b,[x/2+.002,0,.017])
  }else if(shape==='cube'){
   const tile=paint(c=>{
    c.fillStyle='#20262a';c.fillRect(0,0,512,512)
    for(let r=0;r<3;r++)for(let col=0;col<3;col++){
     c.fillStyle=['#f5cd37','#256cc6','#ec504b','#4cb466','#f2f0e3'][(r*3+col)%5]
     c.fillRect(col*168+12,r*168+12,150,150)
    }
   })
   box(p,[x,y,z],tile,0,0,0)
  }else if(shape==='mouse'){
   const shell=mesh(p,new T.SphereGeometry(1,30,20),color);shell.scale.set(x/2,y/2,z/2)
  }else{
   const coating=shape==='carton'?paint(c=>{
    c.fillStyle=color;c.fillRect(0,0,512,512);c.fillStyle='#f5f2df';c.fillRect(0,110,512,220)
    c.fillStyle='#182b39';c.font='bold 52px system-ui';c.textAlign='center';c.fillText(name,256,236,450)
   }):color
   box(p,[x,y,z],coating,0,0,0)
  }
 }else if(i<2){cyl(p,.032,.087,label(i,true));for(let z of [-.044,.044])cyl(p,.033,.003,i===1&&z>0?0xffd22c:0xadb1b6,z)}
 else if(i<4){
 const l=label(i),top=new T.MeshStandardMaterial({color:colors[i]})
 mesh(p,new T.BoxGeometry(.072,.154,.072).rotateX(Math.PI/2),[l,l,top,top,l,l],[0,0,-.008])
 for(let s of [-1,1])box(p,[.04,.072,.003],colors[i],s*.018,0,.077).rotation.y=s*.4
 box(p,[.003,.072,.009],colors[i],0,0,.085)
 }else if(i===4){
 const g=new T.CylinderGeometry(.043,.036,.099,60,1,true).rotateX(Math.PI/2)
 mesh(p,g,0x372431);const inner=mesh(p,g,0xffebd4);inner.material.side=T.BackSide
 cyl(p,.036,.003,0xeee0cc,-.048);mesh(p,new T.TorusGeometry(.043,.0018,8,64),0xfff1de,[0,0,.049])
 }else{
 cyl(p,.05,.292,0xa8b59b);cyl(p,.052,.009,0xdce3c4,.145);cyl(p,.021,model==="dex1"?.024:.006,0xf8f1cf,model==="dex1"?.162:.151)
 const points=[[0,-.046,.129],[0,-.084,.12],[0,-.087,.051],[0,-.05,-.024]].map(v=>new T.Vector3(...v))
 mesh(p,new T.TubeGeometry(new T.CatmullRomCurve3(points),28,.006,10,false),0xa8b59b)
 }
}
const debug=new T.Group();scene.add(debug)
function dot(r,color){
 const mat=new T.MeshBasicMaterial({color,depthTest:false,depthWrite:false})
 const o=new T.Mesh(new T.SphereGeometry(r,12,8),mat);o.renderOrder=20;debug.add(o);return o
}
const tips=Array.from({length:12},()=>dot(.005,0x00e3b0)),com=dot(.011,0x2859d9)
const soleMarks=[1,-1].map(s=>{
 const ring=new T.LineLoop(new T.BufferGeometry().setFromPoints([[-.09,-.031],[.09,-.031],[.09,.031],[-.09,.031]].map(([x,y])=>new T.Vector3(x+.042,y+.132*s,.001))),new T.LineBasicMaterial({color:0x008b75,depthTest:false,transparent:true,opacity:.85}))
 ring.renderOrder=15;debug.add(ring);return ring
})
function report(){
 const ct=D.contact,feet=new Set(),pads=new Set(),names=new Set()
 for(const tip of tips)tip.visible=false
 for(let i=0;i<D.ncon;i++){
  const c=ct.get(i),a=Math.min(c.geom1,c.geom2),b=Math.max(c.geom1,c.geom2)
  if(a<4&&(b===4||b===5))feet.add(b)
  const objectIndex=sim.M.geom_bodyid[b]-sim.prop
  if(a>=6&&a<sim.first&&objectIndex>=0&&objectIndex<props.length&&c.dist<=0){
   pads.add(a);names.add(plan.names[objectIndex])
   const tip=tips[a-6];tip.visible=true;tip.position.fromArray(c.pos)
  }
  c.delete()
 }
 ct.delete()

 soleMarks.forEach((o,i)=>o.visible=feet.has(4+i))
 const x=D.subtree_com[3],y=D.subtree_com[4]
 com.position.set(x,y,.012)
 const margin=Math.min(x+.051,.135-x,.163-Math.abs(y))
 ui.tips.textContent=pads.size?pads.size+(pads.size===1?' pad touching · ':' pads touching · ')+[...names].join(' + '):'No fingertip contact'
 ui.soles.textContent=kuka?'Parked test chassis':feet.size+' / 2 feet grounded'
 ui.balance.textContent=kuka?'Kinematic arm fit':'Center of mass to stance edge  '+Math.round(margin*1000)+' mm'
 ui.readout.classList.toggle('warn',!pads.size&&plan.events.some(e=>e.t<=sim.time&&e.u>sim.time))
}
ui.markers.onclick=()=>{debug.visible=!debug.visible;ui.readout.hidden=!debug.visible;ui.markers.classList.toggle('active',debug.visible)}
ui.physics.onchange=()=>{sim.assist=ui.physics.value==='assist';sim.reference=ui.physics.value==='reference';playing=false;seek(0)}
function sync(){
 sim.forward();report()
 const x=D.xpos,q=D.xquat
 for(let i=1;i<sim.M.nbody;i++){bodies[i].position.fromArray(x,3*i);bodies[i].quaternion.set(q[4*i+1],q[4*i+2],q[4*i+3],q[4*i])}
}
const views=[[1.47,-.88,1.61,.19,-.07,.96],[.96,.51,1.34,.32,-.07,.882],[.31,0,2.42,.30,-.07,.78],[1.96,-1.68,1.49,.16,-.07,.68]]
let ego=false,closeup=false,view=3
function follow(){
 const current=plan.events.findLast(e=>e.t<=sim.time)||plan.events[0]
 const p=props[current.i].position
 controls.target.copy(p)
 cam.position.copy(p).add(new T.Vector3(.395,-.105,.245))
 cam.lookAt(p)
}
function eyes(){
 const body=bodies[kuka?1:16]
 cam.position.set(.09,0,.389).applyQuaternion(body.quaternion).add(body.position)
 controls.target.set(.39,0,-.04).applyQuaternion(body.quaternion).add(body.position)
 cam.lookAt(controls.target)
}
function camera(i){
 view=i
 ego=i===4;closeup=i===5;controls.enabled=!ego&&!closeup;resize()
 if(ego)eyes()
 else if(closeup)follow()
 else {
 let a=views[i];cam.position.fromArray(a);controls.target.fromArray(a,3);controls.update()}
 document.querySelectorAll('nav button').forEach((b,k)=>b.classList.toggle('active',i===k))
}
document.querySelectorAll('nav button').forEach((b,i)=>b.onclick=()=>camera(i))
function resize(){let w=canvas.clientWidth,h=canvas.clientHeight;cam.aspect=w/h;cam.fov=ego?85:cam.aspect<1?59:37;cam.updateProjectionMatrix();renderer.setSize(w,h,false)}
new ResizeObserver(resize).observe(canvas);resize();camera(Math.max(0,Math.min(5,parseInt(params.get("view")||"3")||0)))
const video=$('video')
if(episode)video.src='episodes/'+episode+'/RGB.mp4'
ui.timeline.max=sim.end
const fmt=t=>Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0')
let playing=false,held=null,dragging=false,acc=0,last=performance.now()
plan.names.forEach((n,i)=>ui.object.add(new Option(n,i)))
ui.tasks.add(new Option('Jump to action',''))
plan.events.forEach((e,i)=>ui.tasks.add(new Option(fmt(e.t)+'  '+e.title,i)))
function show(){
 const t=sim.time,active=plan.events.filter(e=>t>=e.t&&t<e.u),i=plan.events.findLastIndex(e=>e.t<=t)
 ui.title.textContent=sim.free?(held?'Holding '+plan.names[held.i]:'Move an object'):active.length?active.map(e=>e.title).join(' + '):t>=sim.end?'Sequence complete':i<0?(plan.title||'Tabletop manipulation'):plan.events[i].title
 ui.phase.textContent=sim.free?'Free play · MuJoCo':sim.reference?'RGB reference · object poses prescribed':i<0?'RGB reconstruction · '+plan.events.length+' actions':'Action '+(i+1)+' of '+plan.events.length
 ui.timeline.value=t;ui.clock.textContent=fmt(t)+' / '+fmt(sim.end)
 ui.play.textContent=playing?'Ⅱ Pause':'▶ Play';ui.mode.classList.toggle('active',sim.free);ui.mode.textContent=sim.free?'Exit free play':'Free play';ui.tools.hidden=!sim.free
 ui.hint.textContent=sim.reference&&!sim.free?'Estimated motion · Switch to Contacts only or Free play for physics':!sim.assist&&!sim.free?'Contacts only · Grasp forces disabled · Objects can slip or fall':sim.free?'Drag to move · Scroll while holding to change height · Release to drop':'Drag to orbit · Scroll to zoom · Drag a prop to enter free play'
}
let lastVideoSeek = -Infinity
function media(forceSeek = false){
 if(video.hidden)return
 const now = performance.now()
 const drift = Math.abs(video.currentTime - sim.time)
 if (video.readyState >= 1 && (forceSeek || (!video.seeking &&
    drift > (playing ? 0.35 : 0.04) && now - lastVideoSeek > 750))) {
  video.currentTime = sim.time
  lastVideoSeek = now
 }
 video.playbackRate=parseFloat(ui.speed.value)
 if(playing&&video.paused)video.play().catch(()=>{});else if(!playing)video.pause()
}
video.addEventListener('loadedmetadata',()=>media(true))
function seek(t){held=null;sim.seek(t);sync();media(true);show()}
function free(){playing=false;sim.free=true;media();show()}
ui.mode.onclick=()=>sim.free?seek(sim.time):free()
ui.play.onclick=()=>{if(sim.free||sim.time>=sim.end)seek(sim.time>=sim.end?0:sim.time);playing=!playing;media();show()}
ui.reset.onclick=()=>{playing=false;seek(0)}
ui.timeline.oninput=()=>seek(+ui.timeline.value)
ui.tasks.onchange=()=>{if(ui.tasks.value!==''){seek(plan.events[+ui.tasks.value].t);ui.tasks.value=''}}
ui.rgb.onclick=()=>{video.hidden=!video.hidden;ui.rgb.classList.toggle('active',!video.hidden);if(video.hidden)video.pause();else {if(video.readyState===0){video.preload='auto';video.load()}media(true)}}
const offset=new T.Vector3(),ray=new T.Raycaster(),plane=new T.Plane(new T.Vector3(0,0,1),0),pt=new T.Vector3()
function cast(e){let r=canvas.getBoundingClientRect();ray.setFromCamera(new T.Vector2((e.clientX-r.left)*2/r.width-1,1-(e.clientY-r.top)*2/r.height),cam)}
function lift(i){
 free();ui.object.value=i
 const [x,y,z,w,q]=D.qpos.slice(sim.stride+i*7,sim.stride+5+i*7)
 held={i,p:[100*x,100*y,Math.min(78,100*z-76+14),Math.atan2(q,w)*360/Math.PI]};sim.drag=held;show()
}
function drop(){sim.drag=held=null;dragging=false;controls.enabled=!ego&&!closeup;show()}
ui.lift.onclick=()=>lift(+ui.object.value);ui.object.onchange=drop
ui.turn.onclick=()=>{if(!held)lift(+ui.object.value);held.p[3]+=90};ui.drop.onclick=drop
canvas.addEventListener('pointerdown',e=>{
 if(e.button)return
 cast(e);let hit=ray.intersectObjects(props,true)[0];if(!hit)return
 e.stopImmediatePropagation();controls.enabled=false;canvas.setPointerCapture(e.pointerId);dragging=true
 const i=hit.object.parent.userData.index
 if(held?.i!==i)lift(i)
 plane.constant=-.76-held.p[2]/100
 if(ray.ray.intersectPlane(plane,pt))offset.set(held.p[0]/100-pt.x,held.p[1]/100-pt.y,0)
},true)
canvas.addEventListener('pointermove',e=>{
 if(!dragging||!held)return;cast(e);plane.constant=-.76-held.p[2]/100
 if(ray.ray.intersectPlane(plane,pt)){pt.add(offset);held.p[0]=T.MathUtils.clamp(pt.x*100,10,60);held.p[1]=T.MathUtils.clamp(pt.y*100,-62,38)}
})
for(let name of ['pointerup','pointercancel'])canvas.addEventListener(name,()=>{if(dragging)drop()})
canvas.addEventListener('wheel',e=>{if(held){e.preventDefault();e.stopImmediatePropagation();held.p[2]=T.MathUtils.clamp(held.p[2]-e.deltaY*.03,plan.H[held.i],78)}},{capture:true,passive:false})
window.onkeydown=e=>{if(e.code==='Space'&&!['BUTTON','SELECT'].includes(e.target.tagName)){e.preventDefault();ui.play.click()}}
function loop(now){
 if(playing||sim.free){
  acc+=Math.min(.2,(now-last)/1000)*(sim.free?1:parseFloat(ui.speed.value))
  while(acc>=.004){sim.step();acc-=.004}
  if(sim.time>=sim.end)playing=false
  sync();if(!sim.free){show();media()}
 }
 last=now;if(ego)eyes();else if(closeup)follow();else controls.update();renderer.render(scene,cam);requestAnimationFrame(loop)
}
function changeVariant(){
 const next=new URL(location.href)
 next.search=new URLSearchParams({v:'4',scene:ui.episode.value,robot:ui.embodiment.value,hand:ui.hand.value,t:ui.episode.value===episode?sim.time.toFixed(3):0,view,assist:ui.episode.value===episode&&ui.embodiment.value===(kuka?'kuka':'g1')?(sim.reference?'reference':sim.assist?'on':'off'):(ui.episode.value||ui.embodiment.value==='kuka'?'reference':'on'),video:video.hidden?'0':'1'})
 location.replace(next)
}
ui.episode.onchange=changeVariant
ui.hand.onchange=changeVariant
ui.embodiment.onchange=changeVariant
const selectedMode=params.get('assist')||(episode||kuka?'reference':'on')
if(selectedMode==='off'||selectedMode==='reference'){
 sim.reference=selectedMode==='reference';sim.assist=false;ui.physics.value=sim.reference?'reference':'raw'
}
if(window.parent!==window)window.parent.postMessage({type:'hot3d-player',url:location.href},location.origin)
if(params.get('video')==='1')ui.rgb.click()
seek(Math.max(0,Math.min(sim.end,Number(params.get('t'))||0)))
for (const panel of document.querySelectorAll('header, footer')) panel.inert = false
ui.load.hidden=true;window.lab={sim,seek,props,cam,plan,renderer};requestAnimationFrame(loop)
