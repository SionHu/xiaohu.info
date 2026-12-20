import * as T from 'three'
import {OrbitControls} from '../OrbitControls.js'
import {inventory} from './inventory.js?v=34'
import {read,visuals} from './rig.js?v=41'
import {dogMesh} from './dog.js'

const ui=Object.fromEntries([...document.querySelectorAll('[id]')].map(e=>[e.id,e]))
const names={dex1:'Dex1',dex3:'Dex3',brainco:'BrainCo'}
const methods={baseline:'Previous fit',pose:'Pose',feedback:'+ Contact',velocity:'Velocity'}
const prefix='canonical/strain/stationary/'
const q=new URLSearchParams(location.search)
let hand=Object.hasOwn(names,q.get('hand'))?q.get('hand'):'dex1'
let strategy=Object.hasOwn(methods,q.get('strategy'))?q.get('strategy'):'velocity'
let index=/^[0-8]$/.test(q.get('trial'))?Number(q.get('trial')):4
let results,frames,groups=[],activeHand,revision=0,playing=false,origin,preview=true
const canvas=document.querySelector('canvas')
const renderer=new T.WebGLRenderer({canvas,alpha:true,antialias:true})
renderer.setPixelRatio(Math.min(2,devicePixelRatio))
const scene=new T.Scene(),camera=new T.OrthographicCamera(-1,1,1,-1,.01,10)
camera.up.set(0,0,1);camera.position.set(.56,-2,.79)
const controls=new OrbitControls(camera,canvas)
controls.target.set(0,0,.22);controls.enablePan=false;controls.minZoom=.6;controls.maxZoom=4
controls.update();controls.saveState()
const sun=new T.DirectionalLight(0xffffff,2.1)
sun.position.set(2,-4,5)
const item=dogMesh(),floor=new T.Mesh(new T.BoxGeometry(1,.56,.03),new T.MeshStandardMaterial({color:0xe0e6e3}))
floor.position.set(.1,0,-.015)
const grid=new T.GridHelper(1,20,0xb8c7c2,0xc9d4d0)
grid.rotation.x=Math.PI/2;grid.scale.z=.56;grid.position.set(.1,.0001,.0002)
const dark=new T.MeshStandardMaterial({color:0x354450})
const pale=new T.MeshStandardMaterial({color:0xc5d2da})
const dots=new T.InstancedMesh(new T.SphereGeometry(.0026,12,8),new T.MeshBasicMaterial({color:0xf56c20,depthTest:false}),512)
dots.renderOrder=4;dots.count=0;dots.frustumCulled=false
scene.add(grid,sun,item,floor,dots,new T.HemisphereLight(0xffffff,0xdde7ff,1.8))
function draw(){renderer.render(scene,camera)}
item.userData.repaint=draw
controls.addEventListener('change',draw)
new ResizeObserver(()=>{
 const w=canvas.clientWidth,h=canvas.clientHeight
 if(!w||!h)return
 renderer.setSize(w,h,false)
 const u=Math.min(w/.92,h/.67)
 camera.right=w/2/u;camera.left=-camera.right;camera.top=h/2/u;camera.bottom=-camera.top
 camera.updateProjectionMatrix();draw()
}).observe(canvas)
function rig(h,links,count){
 if(activeHand===h)return
 activeHand=h
 for(const g of groups)scene.remove(g)
 groups=Array.from({length:count},(_,i)=>{
  const g=new T.Group()
  if(i>=count/2)g.scale.x=-1
  for(const l of links.filter(l=>l.index===i%(count/2))){
   const m=new T.Mesh(l.geo,/base|wrist|distal|palm/.test(l.file)?dark:pale)
   m.applyMatrix4(new T.Matrix4().set(...l.pose.flat()));g.add(m)
  }
  scene.add(g);return g
 })
}
function show(i){
 if(!frames)return
 const [ms,bodies,shape,contacts,loads,lift]=frames[i]
 for(const [j,[x,y,z,w,a,b,c]] of bodies.entries()){
  groups[j].position.set(x,y,z);groups[j].quaternion.set(a,b,c,w).normalize()
 }
 item.userData.update(shape)
 dots.count=Math.min(contacts.length,512)
 for(let j=0;j<dots.count;j++)dots.setMatrixAt(j,new T.Matrix4().makeTranslation(...contacts[j]))
 dots.instanceMatrix.needsUpdate=true
 ui.seek.value=i;ui.time.textContent=(ms/1000).toFixed(2)+' s'
 ui.moment.textContent=(ms<450?'Approach':ms<850?'Close':ms<1300?'Lift':'Hold')+' · '+lift.toFixed(1)+' mm clearance'
 ui.force.textContent='Normal load · R '+loads[0].toFixed(1)+' / L '+loads[1].toFixed(1)+' N'
 draw()
}
function pause(){playing=false;ui.play.textContent='Play'}
function tick(now){
 if(!playing)return
 const i=Math.max(0,Math.min(42,Math.floor((now-origin)/50)))
 if(i!==Number(ui.seek.value))show(i)
 if(i<42)requestAnimationFrame(tick);else pause()
}
ui.play.onclick=()=>{
 if(playing)return pause()
 if(preview||Number(ui.seek.value)>=42)show(0)
 preview=false
 origin=performance.now()-50*Number(ui.seek.value);playing=true;ui.play.textContent='Pause';requestAnimationFrame(tick)
}
ui.seek.oninput=()=>{preview=false;pause();show(Number(ui.seek.value))}
ui.reset.onclick=()=>controls.reset()
ui.about.onclick=()=>ui.method.showModal()
ui.close.onclick=()=>ui.method.close()

function outcome(r){
 if(r.blocked)return 'blocked'
 if(r.minJ<=0)return 'inversion'
 if(r.speed>1)return 'speed'
 if(r.pen>=2||r.deck)return 'collision'
 if(r.held<145)return 'short'
 return r.last?'held':'lost'
}
function cell(parent,text,fn,pressed,cls){
 const b=document.createElement(fn?'button':'span')
 b.textContent=text
 if(fn){b.onclick=fn;b.setAttribute('aria-pressed',pressed);b.className=cls}
 parent.append(b);return b
}
function count(r){return r.cases.slice(0,9).filter(a=>a.passed).length}
function result(h,m){return results.rows.find(r=>r.hand===h&&r.method===m)}
function error(e){ui.title.textContent='Replay unavailable · '+e.message;console.error(e)}
async function select(h,m,i){
 const token=++revision
 hand=h;strategy=m;index=i;ui.hand.value=h
 preview=true;pause();frames=null;ui.play.disabled=ui.seek.disabled=true
 for(const [k,v] of Object.entries({sku:'p123',phase:'stationary',hand,strategy,trial:index}))q.set(k,v)
 history.replaceState(null,'','?'+q)
 if(parent!==window)parent.postMessage({type:'canonical-selection',url:location.href},location.origin)
 const row=result(h,m),a=row.cases[i],p=row.plan
 ui.title.textContent=names[h]+' · '+methods[m]
 ui.subtitle.textContent='μ '+a.mu+' · '+a.offset+' mm · '+(a.passed?'Held at both timesteps':'Failed')
 ui.plan.textContent=p.direction+' approach · '+p.twist.toFixed(1)+'° wrist · XYZ shift '+p.shift.map(v=>(v*1000).toFixed(1)).join(', ')+' mm'
 ui.compare.replaceChildren();ui.grid.replaceChildren();ui.audit.replaceChildren()
 for(const title of ['Hand',...Object.values(methods)])cell(ui.compare,title)
 for(const key of Object.keys(names)){
  cell(ui.compare,names[key])
  for(const method of Object.keys(methods)){
   const n=count(result(key,method))
   const b=cell(ui.compare,n+'/9',()=>select(key,method,i).catch(error),key===h&&method===m,n===0?'none':n===9?'held':'some')
   b.title=names[key]+' · '+methods[method]+' · '+n+'/9';b.setAttribute('aria-label',b.title)
  }
 }
 ui.count.textContent=count(row)+'/9 held'
 for(const title of ['μ / Y','−10 mm','0 mm','+10 mm'])cell(ui.grid,title)
 row.cases.slice(0,9).forEach((v,j)=>{
  if(j%3===0)cell(ui.grid,v.mu)
  const labels=v.runs.map(outcome)
  const b=cell(ui.grid,labels[0]===labels[1]?labels[0]:'split',()=>select(h,m,j).catch(error),j===i,v.passed?'held':'none')
  b.title='μ '+v.mu+' · '+v.offset+' mm · '+labels.join(' / ');b.setAttribute('aria-label',b.title)
 })
 const ctl=row.control
 ui.trigger.textContent=ctl?'Trigger ≥ '+ctl.threshold+' N · '+Math.round(ctl.brake*100)+'% slower remaining approach · '+ctl.recover+' ms recovery':'Open loop · fixed approach and closure timing'
 if(ctl?.damping)ui.trigger.textContent+=' · 200 Hz velocity feedback during lift and hold'
 for(const label of ['Paired checks','1 ms','0.5 ms'])cell(ui.audit,label)
 for(const [title,format] of [
  ['Outcome',outcome],['Trigger',r=>r.trigger==null?'—':r.trigger+' ms'],...(ctl?.damping?[[ 'Grip updates',r=>r.updates],['Peak trim¹',r=>r.trimMs.toFixed(2)+' ms']]:[]),['Loaded samples',r=>r.held+'/160'],
  ['Peak joint speed',r=>r.speed.toFixed(3)+'× limit'],['Time of peak speed',r=>r.peakMs+' ms'],['Peak normal load',r=>r.peakN.toFixed(1)+' N'],['Penetration',r=>r.pen.toFixed(2)+' mm'],
  ['Min volume ratio',r=>r.minJ.toFixed(3)],['Max shear / normal',r=>r.shear.toFixed(2)]]){
  cell(ui.audit,title)
  for(const r of a.runs)cell(ui.audit,r.blocked?'Blocked':format(r))
 }
 ui.extra.textContent=(ctl?.damping?'¹ Equivalent travel at the joint speed limit. ':'')+'Extra settings · '+row.cases.slice(9).filter(v=>v.passed).length+'/4 held. Select Method for the criteria.'
 if(a.runs[0].blocked){canvas.hidden=true;ui.moment.textContent='Obstructed start';ui.force.textContent='';return}
 canvas.hidden=false
 const [record,links]=await Promise.all([read(prefix+h+'-'+m+'-'+i+'.json?v=46'),visuals(h)])
 if(token!==revision)return
 frames=record;rig(h,links,frames[0][1].length);show(Number(ui.seek.value))
 ui.play.disabled=ui.seek.disabled=false
}
function navigate(){
 const target=new URL('../../',location.href)
 target.search=new URLSearchParams({scene:'retail',mode:'canonical',sku:ui.sku.value,phase:ui.sku.value==='p123'?ui.phase.value:'transfer',hand})
 window.top.location.href=target.href
}
for(const item of inventory)ui.sku.add(new Option(item.name,item.id))
for(const [k,v] of Object.entries(names))ui.hand.add(new Option(v,k))
ui.sku.value='p123';ui.hand.value=hand;ui.sku.onchange=ui.phase.onchange=navigate
ui.hand.disabled=ui.seek.disabled=true
read(prefix+'results.json?v=46').then(data=>{
 results=data;ui.hand.disabled=false;ui.hand.onchange=()=>select(ui.hand.value,strategy,index).catch(error)
 return select(hand,strategy,index)
}).catch(error)
