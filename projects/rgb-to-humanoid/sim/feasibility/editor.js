import {poseName} from './orientation.mjs?v=41'
import {directions,lengthFor} from './paths.mjs?v=41'
import * as T from 'three'
import {OrbitControls} from '../OrbitControls.js'
import {GLTFLoader} from '../objects/GLTFLoader.js'
import {inventory} from './inventory.js?v=34'
import {visuals,read} from './rig.js?v=41'
import {bagMesh} from './bags.js?v=34'
import {packageMesh} from './packages.js?v=34'
import {replayMesh} from './packageRig.js?v=34'
import {flexSurface} from './flexSurface.js?v=34'

const ui=Object.fromEntries([...document.querySelectorAll('[id]')].map(e=>[e.id,e]))
const names={dex1:'Dex1',dex3:'Dex3',brainco:'BrainCo'}
const q=new URLSearchParams(location.search)
const methods={fixed:'Fixed',contact:'Contact IK',huro:'HuRo + IK',directional:'Path search',orientation:'Wrist search'}
let method=Object.hasOwn(methods,q.get('method'))?q.get('method'):'fixed'
const notes={
 orientation:'Run to select a path, then test seven wrist orientations with that same grip.',
 directional:'Three paths × two finger fits. Run to search this target in MuJoCo.',
 fixed:'Preset closure at the selected target.',
 contact:'Fits wrist position and finger closure to opposing contact points before the approach.',
 huro:'Fits the same contacts with a finger posture estimated from two RGB frames using HuRo.'
}
const clips={
 p123:'Pure Harmony bag · 6.667–6.833 s. Proxy for Supreme Source, with one observed hand mirrored.',
 p062:'Chips Oman · 15.167–15.333 s. Proxy for Lay’s. The clip shows shelf fronting.',
 'beef-profile':'Canned food stocking · 2.167–2.333 s. The exact flavor is unverified.',
 p010:'Quaker Lightly Salted · 27.833–28 s in the shelf excerpt.',
 p046:'De Cecco carton · 4.833–5 s. Exact pasta cut unverified.'
}
const published={}
function reportPath(k,m){return m==='fixed'?'primitives/'+k+'.json':'strategies/'+k+'-'+m+'.json'}
const definitions=await read('primitives/sites.json')
const ids=inventory.map(i=>i.id)
let id=ids.includes(q.get('sku'))?q.get('sku'):'beef-profile'
let hand=Object.hasOwn(names,q.get('hand'))?q.get('hand'):'dex3'
let localReport,list,index,report,shots,object,scale,mode,revision=0,cell=4
const canvas=document.querySelector('canvas')
const renderer=new T.WebGLRenderer({canvas,alpha:true,antialias:true})
renderer.setPixelRatio(Math.min(2,devicePixelRatio))
const scene=new T.Scene(),cam=new T.PerspectiveCamera(37,1,.001,8)
cam.up.set(0,0,1)
const controls=new OrbitControls(cam,canvas)
controls.enablePan=false
const draw=()=>renderer.render(scene,cam)
controls.addEventListener('change',draw)
const light=new T.DirectionalLight(0xfffaf0,2)
light.position.set(1,-3,4)
const markers=new T.Group(),pose=new T.Group()
scene.add(new T.HemisphereLight(0xffffff,0xc4d0e2,1.9),light,markers,pose)
function reset(){
 if(!scale)return
 const center=new T.Vector3(0,0,scale.z*.5)
 let d=Math.max(scale.z,scale.x)*2.35/Math.min(cam.aspect,1)
 if(mode==='preview'&&pose.children.length){
  const box=new T.Box3().setFromObject(pose,true),span=box.getSize(new T.Vector3())
  box.getCenter(center)
  d=2.24*Math.max(span.z+.22*span.y,(span.x+span.y*.34)/cam.aspect)
 }
 controls.target.copy(center);controls.minDistance=d*.25;controls.maxDistance=d*5
 cam.position.copy(center).addScaledVector(new T.Vector3(.34,-1,.22).normalize(),d)
 controls.update();draw()
}
new ResizeObserver(([{contentRect:r}])=>{
 if(!r.height)return
 renderer.setSize(r.width,r.height,false);cam.aspect=r.width/r.height;cam.updateProjectionMatrix();reset()
}).observe(canvas.parentElement)
ui.home.onclick=reset
function clear(group){
 group.traverse(m=>{
  if(!m.userData.shared)m.geometry?.dispose()
  for(const a of [m.material].flat()){a?.map?.dispose();a?.dispose()}
 })
 group.clear()
}
function dot(group,v,r,color){
 const m=new T.Mesh(new T.SphereGeometry(r,24,16),new T.MeshBasicMaterial({color}))
 m.position.copy(v);group.add(m);return m
}
function mark(){
 clear(markers)
 const s=list[index],u=Math.max(scale.x,scale.z)
 const xs=id==='p123'?[-1,1].map(i=>i*(hand==='dex1'?.057:.052)):[s.x/1000]
 const z=s.z/1000
 object.updateMatrixWorld(true)
 for(const x of xs){
  const ray=new T.Raycaster(new T.Vector3(x,-1,z),new T.Vector3(0,1,0))
  const hits=ray.intersectObject(object,true)
  if(!hits.length)continue
  for(const h of [hits[0],hits.at(-1)]){
   dot(markers,h.point,u*.021,0xffffff)
   const v=h.point.clone();v.y+=Math.sign(v.y)*u*.012
   dot(markers,v,u*.017,0x006c60)
  }
  const entries=directions(id,s)
  for(const path of ['directional','orientation'].includes(method)?entries:entries.slice(0,1)){
   const chosen=!['directional','orientation'].includes(method)||activePath?.direction===path.direction
   const dir=new T.Vector3(s.side,0,s.side?0:1).multiplyScalar(lengthFor(id,s))
   const [dx,dy,dz]=path.entry
   dir.add(new T.Vector3(id==='p123'&&x<0?-dx:dx,dy,dz)).normalize()
   const origin=hits[0].point.clone().addScaledVector(dir,.30*u)
   origin.y-=u*.071
   const size=chosen ? .052 : .033
   markers.add(new T.ArrowHelper(dir.negate(),origin,.26*u,chosen?0x008b80:0x85958e,size*u,size*u))
  }
 }
 draw()
}
function transform(m,[x,y,z,w,a,b,c]){
 m.position.set(x,y,z);m.quaternion.set(a,b,c,w).normalize()
}
const can=()=>new GLTFLoader().loadAsync('beef-profile/can.glb?v=2').then(g=>{
 g.scene.rotation.x=Math.PI/2
 const root=new T.Group();root.add(g.scene);return root
})
async function closure(token){
 const shot=showLive?{frame:currentLive.cases.find(c=>c.hand===hand&&c.mu===.35&&c.offset===0).runs[0].frame}:method!=='fixed'?report.cases.find(c=>c.hand===hand&&c.site===list[index].name&&c.mu===.35&&c.offset===0):shots.find(r=>r.hand===hand&&r.site===list[index].name)
 const [links,meta]=await Promise.all([visuals(hand),id==='p062'?Promise.all([read('p062/surfaces.json'),read('p062/revised/rig.json')]):read('fidelity.json')])
 if(token!==revision)return
 const [bodies,shape,contacts,force,pads=[]]=shot.frame
 let item
 if(id==='beef-profile'){item=await can();transform(item,shape[0])}
 else {
  item=id==='p123'?bagMesh(id):id==='p062'?flexSurface(meta[0].pillow):replayMesh(id,meta[id])
  item.userData.repaint=draw;item.userData.update(shape)
 }
 if(token!==revision)return
 pose.add(item)
 const count=id==='p123'?bodies.length/2:bodies.length
 for(const [i,p] of bodies.entries()){
  const g=new T.Group();transform(g,p);pose.add(g)
  if(i>=count)g.scale.x=-1
  for(const l of links.filter(l=>l.index===i%count)){
   const m=new T.Mesh(l.geo,new T.MeshStandardMaterial({color:/base|wrist|distal|palm/.test(l.file)?0x344751:0xd7e0eb}))
   m.userData.shared=true;m.applyMatrix4(new T.Matrix4().set(...l.pose.flat()));g.add(m)
  }
 }
 pads.forEach((p,i)=>{
  const pad=new T.Mesh(new T.BoxGeometry(...meta[1][hand].pads[i]),new T.MeshStandardMaterial({color:0x168b91}))
  transform(pad,p);pose.add(pad)
 })
 for(const c of contacts)dot(pose,new T.Vector3(...c),.0025,0xf77720).material.depthTest=false
 ui.hint.textContent=(showLive?'Browser · ':'Published · ')+names[hand]+' · μ 0.35 · 0 mm · '+contacts.length+' contacts · '+force+' N'+(method==='orientation'&&activePath?' · '+poseName(activePath.angle):'')
 reset()
}
function setMode(next){
 const fit=mode==='preview'||next==='preview'
 mode=next;const token=++revision
 for(const k of ['place','rotate','preview'])ui[k].setAttribute('aria-pressed',k===mode)
 controls.enabled=mode!=='place'
 canvas.style.cursor=mode==='place'?'crosshair':'grab'
 clear(pose);object.visible=markers.visible=mode!=='preview'
 ui.hint.textContent=mode==='place'?'Tap the mesh to set the target':mode==='preview'?'Loading hand…':'Drag to orbit · Teal markers show planned contacts'
 if(mode==='preview')closure(token).catch(e=>{ui.hint.textContent='Preview unavailable';console.error(e)})
 if(fit)reset()
 draw()
}
for(const k of ['place','rotate','preview'])ui[k].onclick=()=>setMode(k)
const storage=()=> 'retail-grasps-v1-'+id
function save(){
 try{localStorage.setItem(storage(),JSON.stringify(list))}
 catch{ui.status.textContent='Storage unavailable. Export your draft before leaving.'}
}
function replace(x,z,side){
 const s=list[index]
 if(!Number.isFinite(x+z)||z<0||z>scale.z*1000||Math.abs(x)>scale.x*500){
  update();ui.run.disabled=true;ui.status.textContent='Outside bounds. Re-select a target to run.';return
 }
 const ray=new T.Raycaster(new T.Vector3(x/1000,-1,z/1000),new T.Vector3(0,1,0))
 if(!ray.intersectObject(object,true).length){update();ui.run.disabled=true;ui.status.textContent='Outside silhouette. Re-select a target to run.';return}
 preferPublished=false;Object.assign(s,{x,z,side});update();save()
}
canvas.addEventListener('click',e=>{
 if(mode!=='place')return
 const b=canvas.getBoundingClientRect(),ray=new T.Raycaster()
 ray.setFromCamera(new T.Vector2(2*(e.clientX-b.left)/b.width-1,1-2*(e.clientY-b.top)/b.height),cam)
 const p=ray.intersectObject(object,true)[0]?.point
 if(p)replace(id==='p123'?0:Math.round(p.x*10000)/10,Math.round(p.z*10000)/10,list[index].side)
 else ui.hint.textContent='Tap directly on the product'
})
for(const k of ['x','z','side'])ui[k].onchange=()=>replace(ui.x.valueAsNumber,ui.z.valueAsNumber,+ui.side.value)
ui.add.onclick=()=>{
 const name=prompt('Name this grasp')
 if(!name?.trim())return
 if(list.some(s=>s.name===name.trim())){ui.status.textContent='Choose a unique name.';return}
 list.push({...list[index],name:name.trim()});index=list.length-1;update();save()
}
ui.remove.onclick=()=>{list.splice(index,1);index=0;update();save()}
ui.reset.onclick=()=>{list[index]={...definitions[id][index]};update();save()}
ui.import.onclick=()=>ui.file.click()
ui.file.onchange=async()=>{
 try{
  const r=JSON.parse(await ui.file.files[0].text())
  if((r.method&&r.method!=='fixed')||r.sku!==id||r.mesh!==report.mesh||r.engine!==report.engine||r.cases.length!==r.sites.length*27)throw Error()
  for(const s of r.sites){
   if(!list.some(t=>['name','x','z','side'].every(k=>t[k]===s[k])))throw Error()
   for(const key of Object.keys(names)){
    const rows=r.cases.filter(c=>c.site===s.name&&c.hand===key)
    if(rows.length!==9||rows.some((c,i)=>c.offset!==i%3*10-10||c.mu!==[.15,.35,.65][Math.floor(i/3)]||
       c.runs.length!==2||c.runs.some(v=>!Number.isFinite(v.lift+v.rate))))throw Error()
   }
  }
  localReport=r;update()
 }catch{ui.status.textContent='Select a matching MuJoCo results file for this product and draft.'}
 ui.file.value=''
}
ui.download.onclick=()=>{
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([JSON.stringify({[id]:list},null,2)],{type:'application/json'}))
 a.download=id+'-grasps.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
function button(parent,text,on,fn,extra){
 const b=document.createElement('button');b.textContent=text
 if(extra){const span=document.createElement('span');span.textContent=extra;b.append(span)}
 b.onclick=fn;b.setAttribute('aria-pressed',on);parent.append(b);return b
}
const success=c=>['stack','placed'].includes(c.decision)
function results(source=report){
 const rows=source.cases.filter(c=>c.site===list[index].name)
 ui.hands.replaceChildren()
 for(const [n,label] of Object.entries(names)){
  const r=rows.filter(c=>c.hand===n)
  button(ui.hands,label,n===hand,()=>{hand=n;update(mode)},r.filter(success).length+'/9 · '+r.filter(c=>c.reason).length+' review')
 }
 const r=rows.filter(c=>c.hand===hand)
 ui.grid.replaceChildren()
 function label(text){const el=document.createElement('span');el.textContent=text;ui.grid.append(el)}
 ;['μ / mm','−10','0','+10'].forEach(label)
 r.forEach((c,i)=>{
  if(i%3===0)label(c.mu)
  const b=button(ui.grid,success(c)?'Pass':c.decision,i===cell,()=>{cell=i;results(source)})
  b.className=success(c)?'ok':c.reason?'review':''
  b.setAttribute('aria-label',c.mu+' friction, '+c.offset+' mm, '+(c.reason||c.decision))
 })
 const c=r[cell],a=c.runs[0]
 ui.detail.textContent=names[hand]+' · '+(c.reason||c.decision)+' · μ '+c.mu+' · '+c.offset+' mm. Lift '+(+a.lift.toFixed(2))+' mm. Peak speed '+Math.round(100*Math.max(...c.runs.map(r=>r.rate)))+'% of limit. Outcomes at 1 and 0.5 ms: '+c.runs.map(r=>r.status).join(' / ')+'.'
 if(showLive&&definitions[id][index]){
  const baseline=report.cases.find(v=>v.hand===hand&&v.site===definitions[id][index].name&&v.offset===c.offset&&v.mu===c.mu)
  ui.detail.textContent+=' Published target · '+(baseline.reason||baseline.decision)+'.'
 }
}
function choose(m,n=hand){
 if(job)return
 method=m;hand=n;preferPublished=false
 update(mode==='preview'?'preview':'rotate')
}
function compare(s,tested){
 ui.methods.replaceChildren()
 for(const [m,name] of Object.entries(methods))button(ui.methods,name,method===m,()=>choose(m))
 ui.methodNote.textContent=method==='huro'&&tested?
  'HuRo + IK · Offline MuJoCo screening for approach clearance, finger preshape and weight support during transfer.':
  notes[method]+(method==='huro'?' Custom target · no offline screening.':'')
 ui.origin.textContent=clips[id]
 const screen=tested&&method==='huro'&&screened.huro[hand][index]?.screen
 if(screen){
  const pct=x=>Math.round(x*100)+'%'
  ui.methodNote.textContent+=' Planning only · μ 0.48 · '+pct(screen.support)+' signed weight support · '+pct(screen.contact)+' of transfer with ≥2 loaded links.'
 }
 activePath=['directional','orientation'].includes(method)?(showLive?currentLive.plans[hand]:tested?(method==='orientation'?poses:paths)[hand][index]:null):null
 ui.poses.hidden=method!=='orientation'||!activePath
 ui.angleRows.replaceChildren()
 if(!ui.poses.hidden){
  const a=activePath
  const best=a.orientations.find(r=>r.angle.join()===a.angle.join())
  const viable=a.orientations.filter(r=>['placed','stack'].includes(r.decision)).length
  ui.methodNote.textContent=names[hand]+' · '+poseName(a.angle)+' · '+a.direction+' · '+a.fit+'. '+(viable?viable+'/7 passed planning.':'No pose passed planning. Best score only.')
  for(const r of a.orientations){
   const row=ui.angleRows.insertRow()
   if(r===best)row.className='selected'
   for(const v of [poseName(r.angle),r.reason||r.decision,r.held,r.score.toFixed(4)])row.insertCell().textContent=v
  }
  const base=showLive?getRun(s,'directional'):published.directional
  const count=r=>r.cases.filter(c=>c.site===s.name&&c.hand===hand&&success(c)).length
  ui.poseDelta.textContent=base?'Accepted · Path '+count(base)+'/9 → Wrist '+count(showLive?currentLive:report)+'/9':'Run Path search on this edited target to compare scores.'
 }
 ui.probes.hidden=method!=='directional'
 ui.probeRows.replaceChildren()
 if(activePath&&method==='directional'){
  const a=activePath
  ui.methodNote.textContent=names[hand]+' · '+a.direction+' · '+a.fit+' · '+a.probes.length+' candidates. '+(a.screen.decision==='stack'||a.screen.decision==='placed'?'Passed planning trial.':'Planning outcome · '+a.screen.decision+'.')
  for(const probe of a.probes){
   const row=ui.probeRows.insertRow()
   if(probe.direction===a.direction&&probe.fit===a.fit)row.className='selected'
   for(const v of [probe.direction,probe.fit,probe.screen.decision,probe.screen.score.toFixed(2)])row.insertCell().textContent=v
  }
 }else if(method==='directional')ui.probes.hidden=true
 ui.matrix.replaceChildren()
 const label=(tag,v)=>{const node=document.createElement(tag);node.textContent=v;ui.matrix.append(node)}
 label('small','Pass · Review')
 for(const n of Object.values(names))label('span',n)
 for(const [m,title] of Object.entries(methods)){
  const src=showLive||!tested?getRun(s,m):published[m]
  label('b',title)
  for(const n of Object.keys(names)){
   const rows=src?.cases.filter(c=>c.site===s.name&&c.hand===n)??[]
   const passes=rows.filter(success).length
   const b=button(ui.matrix,rows.length?passes+' · '+rows.filter(c=>c.reason).length:'—',method===m&&hand===n,()=>{
    method=m;hand=n;preferPublished=!showLive&&tested;update(mode==='preview'?'preview':'rotate')
   })
   b.disabled=!rows.length
   b.setAttribute('aria-label',title+' '+names[n]+(rows.length?' '+passes+' passes':' untested'))
   if(passes)b.className='pass'
  }
 }
 ui.caption.textContent=(showLive||!tested?'Browser runs only. Dashes indicate untested strategies.':'Published runs. Select a cell to inspect one hand.')+' Nine conditions per cell.'
}
function update(next='rotate'){
 report=published[method]
 ui.import.disabled=method!=='fixed'
 const s=list[index],base=definitions[id][index],tested=base&&['name','x','z','side'].every(k=>base[k]===s[k])
 ui.sites.replaceChildren()
 list.forEach((t,i)=>button(ui.sites,t.name,i===index,()=>{index=i;preferPublished=false;update()},['Left','Top','Right'][t.side+1]))
 ui.x.value=s.x;ui.z.value=s.z;ui.side.value=s.side
 ui.x.disabled=id==='p123';ui.side.disabled=['p123','beef-profile'].includes(id)
 ui.remove.hidden=!!base;ui.reset.hidden=!base;ui.reset.disabled=!!tested
 const custom=method==='fixed'&&!tested&&localReport?.sites.some(t=>['name','x','z','side'].every(k=>t[k]===s[k]))
 currentLive=getRun(s)
 showLive=!!currentLive&&!preferPublished
 compare(s,tested)
 ui.source.hidden=!currentLive
 ui.reference.disabled=!tested
 ui.live.setAttribute('aria-pressed',showLive)
 ui.reference.setAttribute('aria-pressed',!showLive)
 ui.diff.hidden=!currentLive
 if(currentLive){
  const baseRows=base?report.cases.filter(c=>c.site===base.name):[]
  const changed=baseRows.filter((c,i)=>c.decision!==currentLive.cases[i].decision).length
  ui.diff.textContent=baseRows.length?(tested?changed+' of 27 outcomes differ from published. ':'Original target at '+base.z+' mm. ')+
   'Published passes · '+Object.keys(names).map(n=>names[n]+' '+baseRows.filter(c=>c.hand===n&&success(c)).length+'/9').join(' · '):'Custom target · No published baseline'
 }
 ui.status.textContent=(showLive?'Browser result':tested?'Tested':custom?'Local results · unverified':'Local draft')+(id==='p123'?' · Paired at ±'+(hand==='dex1'?57:52)+' mm':id==='beef-profile'?' · Top approach only':' · Opposed across depth')
 if(method==='orientation')ui.status.textContent=activePath?activePath.direction+' · '+poseName(activePath.angle)+' · fixed wrist angle':'Six paths and fits, then seven wrist poses'
 if(method==='directional')ui.status.textContent=(tested?'Tested':showLive?'Browser result':'Draft')+' · '+(activePath?.direction||'Three paths')+' · fixed wrist orientation'
 ui.status.className=tested?'':'draft'
 ui.preview.disabled=showLive?!currentLive.cases.find(c=>c.hand===hand&&c.mu===.35&&c.offset===0).runs[0].frame:!tested
 ui.results.hidden=!tested&&!custom&&!showLive;ui.draft.hidden=!ui.results.hidden;ui.data.hidden=!!custom&&!showLive
 if(liveUrl)URL.revokeObjectURL(liveUrl)
 liveUrl=showLive?URL.createObjectURL(new Blob([JSON.stringify(currentLive)],{type:'application/json'})):null
 ui.data.href=liveUrl||reportPath(id,method)
 ui.data.download=id+'-'+method+(showLive?'-browser':'-published')+'.json'
 if(!ui.results.hidden)results(showLive?currentLive:custom?localReport:report)
 if(ui.preview.disabled&&next==='preview')next='rotate'
 if(!job){
  ui.run.disabled=false
  ui.activity.textContent=currentLive?'Last run · '+new Date(currentLive.created).toLocaleString():'27 conditions · '+(['p123','p062'].includes(id)?'Bags can take several minutes. Keep this tab open.':'Two timesteps · Runs on this device')
 }
 mark();setMode(next)
 const url=new URL(location.href)
 url.searchParams.set('sku',id);url.searchParams.set('hand',hand);url.searchParams.set('site',index);url.searchParams.set('method',method)
 history.replaceState(null,'',url)
 if(parent!==window)parent.postMessage({type:'grasp-selection',url:url.href},location.origin)
}
let screened,paths,activePath,poses
async function load(){
 ui.sku.value=id
 const path='primitives/'+id
 ;[report,shots,object]=await Promise.all([read(path+'.json'),read(path+'-closure.json'),id==='beef-profile'?can():id==='p123'?bagMesh(id):packageMesh(id)])
 published.fixed=report
 ;[published.contact,published.huro,screened,published.directional,paths,published.orientation,poses]=await Promise.all([read(reportPath(id,'contact')),read(reportPath(id,'huro')),read('strategies/'+id+'-plans.json'),read(reportPath(id,'directional')),read('strategies/'+id+'-paths.json'),read(reportPath(id,'orientation')),read('strategies/'+id+'-poses.json')])
 for(const [m,r] of Object.entries(published)){
  if(r.mesh!==report.mesh||r.engine!==report.engine||r.cases.length!==81||JSON.stringify(r.sites)!==JSON.stringify(definitions[id])||(r.method||'fixed')!==m)throw Error('Stale results')
 }
 object.userData.repaint=draw
 if(id==='p046')object.rotation.x=Math.PI/2
 const bb=new T.Box3().setFromObject(object,true)
 scale=bb.getSize(new T.Vector3());object.position.z-=bb.min.z;scene.add(object)
 list=structuredClone(definitions[id])
 try{list=JSON.parse(localStorage.getItem(storage()))||list}catch{}
 index=list[+q.get('site')]?+q.get('site'):0
 ui.data.href=path+'.json'
 ui.legend.textContent='Passes per 9 trials · Review cases excluded from passes'
 ui.task.textContent=({
 p123:'Two mirrored hands, 2.268 kg elastic pouch. Mirrored grips vary by height.',
 p062:'Compliant pads, reinforced 105-node flex bag. 231.33 g.',
 p010:'140.61 g rigid stack and passive wrapper joint.',
 p046:'483.59 g rigid box including an estimated 30 g carton.',
 'beef-profile':'95.25 g profiled can. Three closure heights. Offset along depth.'
 })[id]+(id==='beef-profile'?' Stack on another can 180 mm away.':' Transfer 240 mm. Offset along depth.')
 update();reset()
 if(q.get('summary')==='1')ui.overview.click()
}
for(const i of inventory)ui.sku.add(new Option(i.name,i.id))
ui.sku.onchange=()=>{const url=new URL(location.href);url.searchParams.set('sku',ui.sku.value);url.searchParams.delete('site');location.replace(url)}
let job=null,currentLive=null,showLive=false,preferPublished=false,liveUrl=null
const runs=new Map()
const keyFor=(s,m=method)=>(m==='orientation'?'grasp-run-v41-wrist-':m==='fixed'?'grasp-run-v36-':'grasp-run-v40-'+m+'-')+id+'-'+JSON.stringify([s.name,s.x,s.z,s.side])
function getRun(s,m=method){
 const key=keyFor(s,m)
 try{
  const r=runs.get(key)||JSON.parse(localStorage.getItem(key))
  if(r?.mesh===report.mesh&&r.engine===report.engine&&r.cases.length===27)return r
 }catch{}
 return null
}
ui.live.onclick=()=>{preferPublished=false;update()}
ui.reference.onclick=()=>{preferPublished=true;update()}
function finishRun(message){
 const active=job
 if(!active)return
 job=null
 clearInterval(active.timer)
 for(const w of active.workers)w.terminate()
 for(const e of active.locked)e.disabled=false
 ui.run.classList.remove('running');ui.run.textContent='Run all three hands'
 ui.progress.hidden=true
 update()
 ui.activity.textContent=message
}
ui.run.onclick=()=>{
 if(job){finishRun('Cancelled. Previous results are unchanged.');return}
 const site={...list[index]},workers=[],rows=new Array(27),plans={}
 const locked=[...document.querySelectorAll('#methods button,#matrix button,#sites button,#side,#x,#z,#add,#remove,#reset,#sku,#place,#import,#preview,#hands button,#source button,#grid button')].filter(e=>!e.disabled)
 const task={workers,locked}
 job=task
 setMode('rotate')
 locked.forEach(e=>e.disabled=true)
 ui.run.textContent='Cancel run';ui.run.classList.add('running')
 ui.progress.hidden=false;ui.progress.value=0
 const start=performance.now(),counts=[0,0,0]
 const testedPath=definitions[id].some(t=>t.x===site.x&&t.z===site.z&&t.side===site.side)
 const tick=()=>{ui.activity.textContent=(!testedPath&&!counts.some(Boolean)?(method==='orientation'?'Searching path and wrist · ':method==='directional'?'Searching six candidates · ':''):'')+'Dex1 '+counts[0]+'/9 · Dex3 '+counts[1]+'/9 · BrainCo '+counts[2]+'/9 · '+Math.round((performance.now()-start)/1000)+' s'}
 tick();task.timer=setInterval(tick,1000)
 const failed=why=>{if(job===task)finishRun('Run stopped. '+why)}
 try{
  Object.keys(names).forEach((n,h)=>{
   const worker=new Worker(new URL('./trial-worker.js?v=41',import.meta.url),{type:'module'})
   workers.push(worker)
   worker.onerror=e=>failed(e.message||'Could not start MuJoCo. Try reloading the page.')
   worker.onmessage=({data:{error,row,i,plan}})=>{
    if(task!==job)return
    if(error){failed(error);return}
    if(row.hand!==n||row.site!==site.name||i<0||i>8||rows[h*9+i]){failed('Invalid trial response.');return}
    if(plan)plans[n]=plan
    rows[h*9+i]=row;counts[h]++;ui.progress.value++;tick()
    if(ui.progress.value!==27)return
    const result={sku:id,method,plans,mesh:report.mesh,engine:report.engine,backend:'MuJoCo WASM',created:Date.now(),sites:[site],cases:rows}
    const key=keyFor(site)
    runs.set(key,result)
    let saved=true
    try{localStorage.setItem(key,JSON.stringify(result))}catch{saved=false}
    preferPublished=false;cell=4
    finishRun('27 conditions complete · 54 rollouts · '+(!testedPath?(method==='orientation'?'78 planning rollouts · ':method==='directional'?'36 planning rollouts · ':''):'')+(saved?'Saved on this device':'Session only. Download to keep.'))
   }
   worker.postMessage({sku:id,hand:n,site,method,engine:report.engine})
  })
 }catch(e){failed(e.message)}
}
addEventListener('pagehide',()=>{if(job)finishRun('Cancelled on leaving editor.')})
load().catch(e=>{ui.hint.textContent='Cannot verify model or trial data.';console.error(e)})
ui.close.onclick=()=>ui.summary.close()
ui.summary.onclose=()=>{
 const u=new URL(location.href);u.searchParams.delete('summary')
 history.replaceState(null,'',u)
 if(parent!==window)parent.postMessage({type:'grasp-selection',url:u.href},location.origin)
}
let allReports
async function overview(){
 allReports??=Promise.all(ids.filter(k=>k!=='p062').map(k=>Promise.all(Object.keys(methods).map(m=>read(reportPath(k,m))))))
 const all=await allReports
 ui.totals.replaceChildren()
 const metric=ui.overviewMode.value
 const score=c=>metric==='pass'?success(c):metric==='review'?!!c.reason:
  !c.reason&&!['collision','overlap','blocked'].includes(c.decision)&&c.runs.every(a=>a.held>=(a.deck===undefined?145:130))
 const metricName=ui.overviewMode.selectedOptions[0].textContent
 const table=document.createElement('table')
 const header=table.insertRow()
 for(const label of [metricName,...Object.values(names)]){
  const th=document.createElement('th');th.textContent=label;header.append(th)
 }
 for(const [i,methodName] of Object.values(methods).entries()){
  const row=table.insertRow()
  const label=document.createElement('th');label.textContent=methodName;row.append(label)
  for(const n of Object.keys(names)){
   const samples=all.flatMap(series=>series[i].cases.filter(c=>c.hand===n))
   const cell=row.insertCell(),v=samples.filter(score).length
   cell.textContent=v+' / '+samples.length
   if(v&&metric!=='review')cell.className='good'
  }
 }
 ui.aggregate.replaceChildren(table)
 ui.changes.hidden=metric!=='pass'
 const methodKeys=Object.keys(methods)
 const pathIndex=methodKeys.indexOf('directional'),wristIndex=methodKeys.indexOf('orientation')
 ui.changes.textContent='Wrist vs Path · paired passes gained / lost · '+Object.entries(names).map(([n,name])=>{
  let gained=0,lost=0
  for(const series of all){
   const before=series[pathIndex].cases
   series[wristIndex].cases.forEach((row,j)=>{
    if(row.hand!==n)return
    if(success(row)&&!success(before[j]))gained++
    if(!success(row)&&success(before[j]))lost++
   })
  }
  return name+' +'+gained+' / −'+lost
 }).join(' · ')
 for(const series of all){
  const r=series[0]
  for(const t of [null,...r.sites]){
   const row=ui.totals.insertRow()
   const name=row.insertCell()
   if(!t)row.className='group'
   name.style.textAlign='left'
   name.textContent=t?t.name:inventory.find(i=>i.id===r.sku).name
   for(const n of Object.keys(names)){
    const counts=series.map(s=>s.cases.filter(c=>(!t||c.site===t.name)&&c.hand===n&&score(c)).length)
    const el=row.insertCell()
    el.textContent=counts.join(' / ')
    if(metric!=='review'&&Math.max(...counts)>0)el.className='good'
   }
  }
 }
}
ui.overview.onclick=()=>{ui.summary.showModal();overview().catch(()=>{ui.summary.querySelector('p').textContent='Comparison data unavailable. Reload to retry.'})}
ui.overviewMode.onchange=overview
