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
function transform(m,[x,y,z,w,a,b,c]){
 m.position.set(x,y,z);m.quaternion.set(a,b,c,w).normalize()
}
const can=()=>new GLTFLoader().loadAsync('beef-profile/can.glb?v=2').then(g=>{
 g.scene.rotation.x=Math.PI/2
 const root=new T.Group();root.add(g.scene);return root
})
const axes={Top:[0,0,1],Front:[0,-1,0],Back:[0,1,0],Left:[-1,0,0],Right:[1,0,0],
 'Top-front':[0,-1,1],'Top-back':[0,1,1],'Top-left':[-1,0,1],'Top-right':[1,0,1],Bottom:[0,0,-1]}
const angles=[-90,-45,0,45,90]
const id=inventory.some(i=>i.id===q.get('sku'))?q.get('sku'):'beef-profile'
const bag=['p062','p123'].includes(id)
const grasp=id==='p123'&&q.get('phase')!=='transfer'
let scores,measurements
function applyPhase(rows,stage){
 if(!grasp)return
 rows.forEach((r,j)=>r.cases.forEach((a,i)=>{
  const k=9*j+i
  const [decision,reason]=scores[stage][k]
  a.decision=decision;a.reason=reason;a.checks=measurements[stage][k]
 }))
}
const hardened=bag&&q.get('material')!=='original'
const materialPath=hardened?'canonical/strain/':'canonical/'
let hand=Object.hasOwn(names,q.get('hand'))?q.get('hand'):'dex1'
let direction=Object.hasOwn(axes,q.get('direction'))?q.get('direction'):'Top'
let twist=angles.includes(+q.get('twist'))?+q.get('twist'):0
let data,index=4,revision=0
const angle=t=>(t>0?'+':'')+t+'°'
const row=(d=direction,t=twist,h=hand)=>data.rows.find(r=>r.hand===h&&r.direction===d&&r.twist===t)
const accepted=c=>['placed','stack','held'].includes(c.decision)
function stats(r){
 const clear=r.cases.filter(c=>c.decision!=='obstructed').length
 const n=ui.metric.value==='clear'?9:clear
 const p=ui.metric.value==='clear'?clear:ui.metric.value==='valid'?clear-r.cases.filter(c=>c.decision==='review').length:r.cases.filter(accepted).length
 return {label:n?p+'/'+n:'×',style:!n?'block':!p?'none':p===n?'all':'some',n,p}
}
const canvas=document.querySelector('canvas')
const renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:true})
renderer.setPixelRatio(Math.min(2,devicePixelRatio))
const scene=new T.Scene(),camera=new T.OrthographicCamera(-1,1,1,-1,.01,20)
camera.up.set(0,0,1)
camera.position.set(1.65,-3,.99)
const controls=new OrbitControls(camera,canvas)
controls.enablePan=false;controls.minZoom=.65;controls.maxZoom=6
const light=new T.DirectionalLight(0xffffff,2)
light.position.set(3,-4,6)
const globe=new T.Group(),pose=new T.Group(),pins=[]
scene.add(globe,pose,light,new T.HemisphereLight(0xffffff,0xd7dfef,2))
function draw(){
 renderer.render(scene,camera)
 if(!globe.visible)return
 const w=canvas.clientWidth,h=canvas.clientHeight,used=[]
 for(const {point,button} of pins){
  const v=point.clone().project(camera)
  const x=T.MathUtils.clamp((1+v.x)*w/2,button.offsetWidth/2+4,w-button.offsetWidth/2-4)
  let y=T.MathUtils.clamp((1-v.y)*h/2,65,h-48)
  const collision=a=>used.some(b=>Math.abs(a-b.y)<28&&Math.abs(x-b.x)<(button.offsetWidth+b.width)/2+3)
  for(let i=1;collision(y)&&i<14;i++){
   const next=y+28*i
   if(next<h-42&&!collision(next)){y=next;break}
   if(y-28*i>58&&!collision(y-28*i)){y-=28*i;break}
  }
  used.push({x,y,width:button.offsetWidth})
  button.style.left=x+'px';button.style.top=y+'px'
 }
}
function resize(){
 const w=canvas.clientWidth,h=canvas.clientHeight
 if(!w||!h)return
 renderer.setSize(w,h,false)
 const unit=Math.min(w-92,h-110)/2
 camera.right=w/2/unit;camera.left=-camera.right;camera.top=h/2/unit;camera.bottom=-camera.top
 camera.updateProjectionMatrix();draw()
}
controls.addEventListener('change',draw)
new ResizeObserver(resize).observe(canvas)
function fit(group,size){
 const box=new T.Box3().setFromObject(group,true)
 const s=size/box.getSize(new T.Vector3()).length()
 group.scale.setScalar(s);group.position.copy(box.getCenter(new T.Vector3())).multiplyScalar(-s)
}
function map(item){
 item.userData.repaint=draw
 if(id==='p046')item.rotation.x=Math.PI/2
 const root=new T.Group();root.add(item);fit(root,1.02);globe.add(root)
 for(const a of [[0,0,0],[Math.PI/2,0,0],[0,Math.PI/2,0]]){
  const points=Array.from({length:100},(_,i)=>new T.Vector3(.82*Math.cos(i*Math.PI/50),.82*Math.sin(i*Math.PI/50),0))
  const circle=new T.LineLoop(new T.BufferGeometry().setFromPoints(points),new T.LineBasicMaterial({color:0xcbd5d2}))
  circle.rotation.set(...a);globe.add(circle)
 }
 for(const [d,v] of Object.entries(axes)){
  const point=new T.Vector3(...v).normalize()
  const arrow=new T.ArrowHelper(point.clone().negate(),point.clone().multiplyScalar(.87),.34,0x888888,.09,.065)
  globe.add(arrow)
  const button=document.createElement('button')
  button.onclick=()=>select(d,twist,hand)
  ui.pins.append(button);pins.push({point,button,arrow,d})
 }
}
function detail(i){
 index=i
 const c=row().cases[i]
 for(const b of ui.conditions.querySelectorAll('button'))b.setAttribute('aria-pressed',b.dataset.i===String(i))
 const reasons={self:'hand overlap',deck:'support plane',object:'product overlap'}
 if(grasp&&c.runs.length){
  const run=c.runs.map((x,k)=>{
   const a=c.checks?.[k]
   return (k?'0.5':'1')+' ms · '+x.held+'/160 held'+(a?' · '+a.bilateral+' bilateral · '+a.rate.toFixed(2)+'× speed · '+a.penetration.toFixed(2)+' mm penetration':'')
  })
  ui.detail.textContent=(c.reason||'Grasp held')+' · '+run.join(' / ')
  return
 }
 ui.detail.textContent='μ '+c.mu+' · '+c.offset+' mm · '+c.decision+' · '+(c.runs.length?
  (c.reason?c.reason+' · ':'')+c.runs.map((r,j)=>(j?'0.5':'1')+' ms '+r.status+' · lift '+r.lift+' mm · error '+r.error+' mm · speed '+r.rate.toFixed(3)+'× limit').join(' / '):
  reasons[c.reason]+', no rollout')
 if(bag&&c.runs.length)ui.detail.textContent+=' · Min volume ratio '+Math.min(...c.runs.map(r=>r.volume)).toFixed(3)
}
function cell(parent,label,style,action,pressed){
 const el=document.createElement(action?'button':'span')
 el.textContent=label;el.className=style||''
 if(action){el.onclick=action;if(pressed!=null)el.setAttribute('aria-pressed',pressed)}
 parent.append(el);return el
}
function select(d,t,h){
 direction=d;twist=t;hand=h;ui.hand.value=h
 for(const [key,value] of Object.entries({sku:id,hand,direction,twist}))q.set(key,value)
 history.replaceState(null,'','?'+q)
 if(parent!==window)parent.postMessage({type:'canonical-selection',url:location.href},location.origin)
 ui.selected.textContent=d+' · '+angle(t)
 ui.target.textContent=data.site.name
 ui.pose.textContent=names[h]+' · '+d+' · '+angle(t)
 ui.matrix.replaceChildren();ui.conditions.replaceChildren();ui.cross.replaceChildren()
 for(const name of ['From',...angles.map(angle)])cell(ui.matrix,name)
 for(const pin of pins){
  const a=pin.d
  cell(ui.matrix,a,'label'+(a===d?' current':''),()=>select(a,t,h))
  for(const b of angles){
   const s=stats(row(a,b))
   const el=cell(ui.matrix,s.label,s.style,()=>select(a,b,h),a===d&&b===t)
   const color=s.style==='some'?'hsl(166,44%,'+Math.round(95-37*s.p/s.n)+'%)':''
   el.style.backgroundColor=color
   el.title=a+' '+angle(b)+' · '+ui.metric.selectedOptions[0].text+' · '+s.label
   el.setAttribute('aria-label',el.title)
   if(b===t){
    pin.button.innerHTML=a+' <b>'+s.label+'</b>';pin.button.title=el.title;pin.button.className=s.style
    pin.button.style.backgroundColor=color
    pin.button.setAttribute('aria-pressed',a===d)
    pin.arrow.setColor(new T.Color(!s.n?0x969fa0:!s.p?0xce7646:s.style==='some'?color:0x00685d))
    pin.arrow.setLength(.34,a===d?.15:.09,a===d?.12:.065)
   }
  }
 }
 for(const [key,name] of Object.entries(names)){
  const r=row(d,t,key),s=stats(r),b=cell(ui.cross,name,'',()=>select(d,t,key),h===key)
  b.innerHTML=name+'<strong>'+s.label+'</strong><small>'+r.cases.filter(c=>c.decision==='obstructed').length+' blocked · '+r.cases.filter(c=>c.decision==='review').length+' review</small>'
 }
 for(const name of ['μ / Y','−10 mm','0 mm','+10 mm'])cell(ui.conditions,name)
 row().cases.forEach((c,i)=>{
  if(i%3===0)cell(ui.conditions,c.mu)
  const blocked=c.decision==='obstructed'
  const b=cell(ui.conditions,blocked?'×':c.decision,blocked?'block':accepted(c)?'all':'none',()=>detail(i))
  b.dataset.i=i;b.title=c.reason||c.decision
 })
 detail(index)
 ui.scope.textContent=grasp?'Both hands loaded above 20 mm for 145/160 samples and at the last sample. Lowering and release excluded. Hand pose shows μ 0.35 and 0 mm.':'Hand pose always shows μ 0.35 and 0 mm. Review counts as a non-pass. × excludes an obstructed start.'
 update()
}
function clearPose(){
 pose.traverse(o=>{if(!o.userData.shared)o.geometry?.dispose();for(const m of [o.material].flat())m?.dispose()})
 pose.clear();pose.scale.setScalar(1);pose.position.setScalar(0)
}
function update(){
 const token=++revision
 clearPose()
 ui.pins.hidden=!globe.visible
 ui.sphere.setAttribute('aria-pressed',globe.visible);ui.grip.setAttribute('aria-pressed',pose.visible)
 ui.hint.textContent=globe.visible?names[hand]+' · '+angle(twist)+' · '+ui.metric.selectedOptions[0].text+' · Drag to orbit':'Loading hand…'
 draw()
 if(pose.visible)closure(token).catch(fail)
}
async function closure(token){
 const shot=row().cases[4]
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
 for(const c of contacts){
  const marker=new T.Mesh(new T.SphereGeometry(.0025),new T.MeshBasicMaterial({color:0xf77720,depthTest:false}))
  marker.position.set(...c);marker.renderOrder=5;pose.add(marker)
 }
 fit(pose,1.9)
 ui.hint.textContent='μ 0.35 · 0 mm · '+(shot.decision==='obstructed'?'Obstructed start · '+shot.reason:'Closure · '+contacts.length+' contacts · '+force+' N')
 draw()
}
function fail(error){ui.hint.textContent='Unavailable · '+error.message;console.error(error)}
async function start(){
 document.getElementById("canStudy").hidden=id!=="beef-profile"
 for(const i of inventory)ui.sku.add(new Option(i.name,i.id))
 ui.sku.value=id
 for(const [k,v] of Object.entries(names))ui.hand.add(new Option(v,k))
 ui.hand.value=hand
 if(bag){
  ui.material.hidden=ui.checks.hidden=false
  ui.material.value=hardened?'strain':'original'
  ui.material.onchange=()=>{q.set('material',ui.material.value);location.replace('?'+q)}
  if(hardened)ui.download.href=materialPath+'comparison.csv?v=44'
  ui.fits.querySelector('a').href='canonical/strain/comparison.csv?v=44'
  ui.checks.onclick=()=>showChecks().catch(fail)
  ui.dismissChecks.onclick=()=>ui.validation.close()
 }
 if(id==='p123'){
  ui.phase.hidden=false;ui.phase.value=grasp?'grasp':'transfer'
  ui.phase.onchange=()=>{
   if(ui.phase.value==='stationary'){
    const url=new URL('../../',location.href)
    url.search=new URLSearchParams({scene:'retail',mode:'canonical',phase:'stationary',sku:id,hand})
    window.top.location.href=url.href
    return
   }
   q.set('phase',ui.phase.value);location.replace('?'+q)
  }
 }
 if(grasp){
  ui.measure.textContent='Lift + carry'
  ui.download.href=ui.fits.querySelector('a').href='canonical/strain/grasp.csv?v=44'
  const prefix='canonical/strain/p123-'+(hardened?'new':'old')
  ;[scores,measurements]=await Promise.all(['-scores','-hold'].map(k=>read(prefix+k+'.json?v=44')))
 }
 ui.sku.onchange=()=>{
  if(ui.sku.value==='p123'){
   const url=new URL('../../',location.href)
   url.search=new URLSearchParams({scene:'retail',mode:'canonical',phase:'stationary',sku:'p123',hand})
   window.top.location.href=url.href
   return
  }
  q.set('sku',ui.sku.value);location.replace('?'+q)
 }
 ui.about.onclick=()=>ui.method.showModal()
 ui.close.onclick=()=>ui.method.close()
 ui.home.onclick=()=>controls.reset()
 ui.hand.disabled=ui.grip.disabled=ui.sphere.disabled=true
 const [report,item]=await Promise.all([read(materialPath+id+'.json?v=44'),id==='beef-profile'?can():id==='p123'?bagMesh(id):packageMesh(id)])
 if(report.sku!==id||report.rows.length!==150)throw Error('Incomplete grid')
 applyPhase(report.rows,'grid');data=report;map(item);pose.visible=false;ui.compareFit.disabled=false
 ui.metric.onchange=()=>select(direction,twist,hand)
 ui.hand.onchange=()=>select(direction,twist,ui.hand.value)
 ui.sphere.onclick=ui.grip.onclick=e=>{
  pose.visible=e.currentTarget===ui.grip;globe.visible=!pose.visible;update()
 }
 ui.hand.disabled=ui.grip.disabled=ui.sphere.disabled=false
 resize();select(direction,twist,hand)
}
start().catch(fail)

async function compareFits(release=['p010','p046'].includes(id),fresh=hardened){
 ui.bagFits.hidden=!hardened
 ui.selectedFit.setAttribute('aria-pressed',fresh)
 ui.frozenFit.setAttribute('aria-pressed',!fresh)
 ui.variants.hidden=!['p010','p046'].includes(id)
 ui.fitNote.hidden=release
 ui.releaseStudy.setAttribute('aria-pressed',release)
 ui.fingerStudy.setAttribute('aria-pressed',!release)
 if(release){
  const rows=await read('canonical/refit/'+id+'-release.json?v=43')
  ui.fitIntro.textContent=inventory.find(i=>i.id===id).name+' · Top 0° · Accepted out of nine starts, ordered original / +1 mm / +3 mm. Only the vertical wrist command changes during set-down and withdrawal. Select a hand for outcomes.'
  ui.fitRows.replaceChildren()
  for(const [key,name] of Object.entries(names)){
   const fits=rows.filter(r=>r.hand===key)
   const button=cell(ui.fitRows,'','',()=>{
    for(const b of ui.fitRows.children)b.setAttribute('aria-pressed',b===button)
    ui.fitCases.replaceChildren()
    for(const title of ['μ / mm','Original','+1 mm','+3 mm'])cell(ui.fitCases,title)
    fits[0].cases.forEach((c,i)=>{
     cell(ui.fitCases,c.mu+' / '+c.offset)
     for(const fit of fits){
      const a=fit.cases[i]
      const el=cell(ui.fitCases,a.reason||a.decision,accepted(a)?'some':'')
      el.title=a.runs.map(r=>r.status+' · '+r.rate.toFixed(3)+'× speed limit').join(' / ')
     }
    })
    ui.fitSummary.textContent='Peak joint speed at μ 0.65 and 0 mm offset, taking the higher of both timesteps. '+fits.map(f=>Math.max(...f.cases[7].runs.map(r=>r.rate)).toFixed(2)+'×').join(' → ')+' the limit. Above 1× fails.'
   })
   button.innerHTML='<b>'+name+'</b>'+fits.map(f=>'<span>'+f.cases.filter(accepted).length+'/9</span>').join('')
   if(key===hand)button.click()
  }
  ui.fits.showModal()
  return
 }
 const report=await read((hardened?materialPath:'canonical/refit/')+id+'-summary.json?v=44')
 applyPhase(report.rows,'refit')
 if(report.selected)applyPhase(report.selected,'selected')
 const count=r=>r.cases.filter(accepted).length
 const outcome=c=>c.decision==='review'?c.reason:c.decision
 ui.fitIntro.textContent=inventory.find(i=>i.id===id).name+' · Original → refit. '+(report.validation?'200 candidates per hand, eight finalists tested at four extra settings.':'40 candidates per hand, one calibration setting.')+' Selection used separate friction and offset settings. This pilot reuses known products and directions.'
 if(bag)ui.fitIntro.textContent=inventory.find(i=>i.id===id).name+' · Directional fit → frozen refit. '+(hardened?'Both use strain hardening. The refit was selected on the original material and replayed without a new search.':'Original material. Selection used 40 proposals per hand.')
 if(fresh)ui.fitIntro.textContent=inventory.find(i=>i.id===id).name+' · Directional fit → new refit. Both use strain hardening. Each hand selected a fit from 40 probes at μ 0.60 and +3 mm. Review, overlap and obstructed probes were ineligible.'
 if(!hardened&&id==='p123')ui.fitIntro.textContent+=' No candidate passed calibration. All 60 side probes inverted the mesh. All three displayed finalists triggered review. These are failed probes, not recommended grasps.'
 if(grasp)ui.fitIntro.textContent+=' Counts score grasp only. Fits were chosen by the earlier transfer experiment.'
 ui.fitRows.replaceChildren()
 for(const fit of (fresh?report.selected:report.rows)){
  const original=row(fit.direction,fit.twist,fit.hand)
  const button=cell(ui.fitRows,'','',()=>{
   for(const b of ui.fitRows.children)b.setAttribute('aria-pressed',b===button)
   ui.fitCases.replaceChildren()
   for(const title of ['μ / mm','Original','Refit'])cell(ui.fitCases,title)
   fit.cases.forEach((c,i)=>{
    cell(ui.fitCases,c.mu+' / '+c.offset)
    for(const test of [original.cases[i],c]){
     const el=cell(ui.fitCases,outcome(test),accepted(test)?'some':'')
     el.title=grasp?test.runs.map(r=>r.held+'/160 held').join(' / '):test.runs.map(r=>r.status+' · '+r.lift+' mm lift · '+r.rate.toFixed(3)+'× limit').join(' / ')
    }
   })
   ui.fitSummary.textContent='Wrist center adjustment from the original fit in XYZ (mm) '+fit.delta.map(v=>v.toFixed(1)).join(', ')+'. Joint speed, inversion and timestep flags still reject a placement.'
  })
  button.innerHTML='<b>'+names[fit.hand]+'</b><span>'+fit.direction+' '+angle(fit.twist)+'</span><b>'+count(original)+'/9 → '+count(fit)+'/9</b>'
  if(fit.hand===hand)button.click()
 }
 ui.fits.showModal()
}
if(id!=='beef-profile'){
 ui.selectedFit.onclick=()=>compareFits(false,true).catch(fail)
 ui.frozenFit.onclick=()=>compareFits(false,false).catch(fail)
 ui.releaseStudy.onclick=()=>compareFits(true).catch(fail)
 ui.fingerStudy.onclick=()=>compareFits(false).catch(fail)
 ui.compareFit.disabled=true
 ui.compareFit.hidden=false
 ui.compareFit.onclick=()=>compareFits().catch(fail)
 ui.dismiss.onclick=()=>ui.fits.close()
}

async function showChecks(){
 const report=await read('canonical/strain/'+id+'-checks.json?v=44')
 ui.product.textContent=inventory.find(i=>i.id===id).name+' · Full transfer diagnostics across all 50 poses. Includes the release phase.'
 ui.counts.replaceChildren();ui.press.replaceChildren()
 for(const title of ['Hand','Tested','Pass','Inverted','Review','Min ratio'])cell(ui.counts,title)
 for(const [h,[before,after]] of Object.entries(report.hands)){
  cell(ui.counts,names[h]);cell(ui.counts,after.tested)
  for(const k of ['passed','inverted','review','minJ']){
   const fmt=v=>k==='minJ'?v.toFixed(2):String(v)
   cell(ui.counts,fmt(before[k])+' → '+fmt(after[k]),k==='inverted'&&!after[k]?'some':'')
  }
 }
 for(const title of ['Step','Load','Compression','Recovery error'])cell(ui.press,title)
 for(const b of report.press){
  for(const v of [b.dt_ms+' ms',b.load_N.toFixed(2)+' N',b.compression_mm.toFixed(2)+' mm',b.recovery_error_mm.toFixed(3)+' mm'])cell(ui.press,v)
 }
 ui.validation.showModal()
}
