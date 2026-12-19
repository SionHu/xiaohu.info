import {STLLoader} from '../STLLoader.js'
import {GLTFLoader} from '../objects/GLTFLoader.js'
const sources=new Map()
let report,otherMaps,drives,checks
import * as T from 'three'
import {OrbitControls} from '../OrbitControls.js'
const $=s=>document.querySelector(s),ui=Object.fromEntries([...document.querySelectorAll('[id]')].map(e=>[e.id,e]))
const video=$('video'),scene=new T.Scene(),camera=new T.PerspectiveCamera(38,1,.002,4),renderer=new T.WebGLRenderer({canvas:$('canvas'),antialias:true})
renderer.setPixelRatio(Math.min(2,devicePixelRatio))
scene.background=new T.Color(0xe6ebf1)
camera.up.set(0,0,1)
const orbit=new OrbitControls(camera,renderer.domElement)
orbit.minDistance=.16;orbit.maxDistance=1.3
ui.reset.onclick=()=>{orbit.target.set(.107,0,.089);camera.position.set(.18,-.56,.36);orbit.update()}
ui.reset.click()
new ResizeObserver(()=>{const {clientWidth:w,clientHeight:h}=ui.stage;renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix()}).observe(ui.stage)
scene.add(new T.HemisphereLight(0xffffff,0xb9c4db,1.9))
const light=new T.DirectionalLight(0xfff5df,2.2); light.position.set(-.2,-.35,.8);scene.add(light)
renderer.shadowMap.enabled=true;light.castShadow=true;Object.assign(light.shadow.camera,{left:-.48,right:.48,top:.48,bottom:-.48,near:.01,far:2});light.shadow.camera.updateProjectionMatrix();light.shadow.mapSize.set(1024,1024);light.shadow.bias=-.0003
function mesh(parent,geo,color){const m=new T.Mesh(geo,new T.MeshStandardMaterial({color,side:T.DoubleSide}));m.castShadow=m.receiveShadow=true;parent.add(m);return m}
const deck=mesh(scene,new T.BoxGeometry(.8,.5,.024),0xc0cddd);deck.position.set(.09,0,-.012)
const grid=new T.GridHelper(.5,20,0x9baab9,0xa8b7c7);grid.rotation.x=Math.PI/2;grid.position.set(.09,0,.0001);scene.add(grid)
const dots=Array.from({length:40},()=>{const m=new T.Mesh(new T.SphereGeometry(.0025),new T.MeshBasicMaterial({color:0x00ec91,depthTest:false}));m.renderOrder=9;m.visible=false;scene.add(m);return m})
let fixed,adaptive,vision,data,hand,frames,chosen,models=[],region,playing=false,begin,rev=0,shown=-1
const cache=new Map()
async function read(path){if(!cache.has(path))cache.set(path,fetch(path+(path.includes('?')?'&':'?')+'rig=3').then(r=>{if(!r.ok)throw Error('Could not load '+path);return r.json()}));return cache.get(path)}
const stls=new Map(),loader=new STLLoader()
async function visuals(key){
 const links=(await read('visual-links.json'))[key]
 return Promise.all(links.map(async link=>{
  const file=link.file
  if(!stls.has(file))stls.set(file,loader.loadAsync('../meshes/'+file).catch(error=>{stls.delete(file);throw error}))
  return {...link,geo:await stls.get(file)}
 }))
}
function geometry(hulls,num,cacheMask,links){
 for(const g of models){scene.remove(g);g.traverse(o=>{if(o.userData.profile)return;if(!o.userData.link)o.geometry?.dispose();o.material?.dispose()})}
 models=Array.from({length:num},()=>new T.Group());scene.add(...models)
 for(const {index,file,pose,geo,pieces} of links){
  if(index>=num-2||hulls.filter(h=>h[0]===index).length<pieces)throw Error('Model and trial version mismatch')
  const dark=/base|wrist|_tip|distal|palm/i.test(file)
  const link=mesh(models[index],geo,dark?0x39485d:0xd7e0eb)
  link.userData.link=true;link.name=file;link.material.roughness=.45;link.material.metalness=.23
  link.applyMatrix4(new T.Matrix4().set(...pose.flat()))
 }
 if(hulls.length!==links.reduce((sum,l)=>sum+l.pieces,0))throw Error('Collision data version mismatch')
 for(const [i,p,f] of hulls){
  const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(p.flat(),3));geo.setIndex(f)
  const flat=geo.toNonIndexed();flat.computeVertexNormals();geo.dispose()
  const part=new T.LineSegments(new T.EdgesGeometry(flat,6),new T.LineBasicMaterial({color:0xe5610c,depthTest:false,transparent:true,opacity:.68}))
  flat.dispose();part.renderOrder=5;part.visible=ui.wire.checked;models[i].add(part)
 }
 const r=(data.width_mm||data.diameter_mm)/2000,h=data.height_mm/1000
 for(const g of models.slice(-2)){
  function cyl(rad,height,color,z=0){const v=mesh(g,new T.CylinderGeometry(rad,rad,height,72),color);v.rotation.x=Math.PI/2;v.position.z=z;return v}
  if(data.geometry==='profile'||data.geometry==='tray'){
   const obj=sources.get(data.id).clone();obj.rotation.x=Math.PI/2
   obj.traverse(o=>{o.userData.profile=true;o.castShadow=o.receiveShadow=true})
   g.add(obj)
  }else {cyl(r,h,0xc59141);cyl(r+.00004,h*.86,0xb53032);cyl(r+.00008,h*.45,0xffefd2)}
  if(g===models.at(-1)&&data.geometry==='tray'){
   const geo=new T.BufferGeometry()
   geo.setAttribute('position',new T.Float32BufferAttribute(cacheMask.samples.flatMap(([x,y,z])=>[x*1.012,y,z]),3))
   region=new T.Points(geo,new T.PointsMaterial({color:0x00dba1,size:4,sizeAttenuation:false}))
   region.visible=ui.mask.checked;g.add(region)
  }else if(g===models.at(-1)){region=cyl((data.wall_mm||data.diameter_mm)/2000+.0003,h*data.mask.heightFraction,0x00dba1);region.visible=ui.mask.checked}
 }
}
ui.wire.onchange=()=>models.slice(0,-2).forEach(g=>g.children.forEach(o=>{if(o.isLineSegments)o.visible=ui.wire.checked}))
ui.mask.onchange=()=>{if(region)region.visible=ui.mask.checked}
ui.rgb.onchange=()=>$('figure').hidden=!ui.rgb.checked
const names={stack:'Stack',miss:'Miss',unsettled:'Off target',collision:'Collision',slip:'Slip'}
const query=new URLSearchParams(location.search)
ui.hand.disabled=true
ui.hand.onchange=()=>{
 hand=ui.hand.value
 select(chosen.mass,chosen.mu,Math.max(0,shown))
}
function effective(c){
 return data===vision&&hand==='brainco'&&ui.reflex.value==='off'&&c.control?{...c,...c.control,off:true,trigger:null,feedback:[]}:c
}
function check(d,c){
 if(c.off)return report[d.id].flags[c.id]
 return checks[d.id][c.seed!==undefined?'rgb':d.strategy?'exact':'fixed'][c.id]
}
function qualified(d,c){
 c=effective(c)
 const note=check(d,c)
 return c.status==='stack'&&!note.speed&&!note.conflict
}
function controls(){
 ui.hand.disabled=false;ui.hand.value=hand
 const url=new URL(location.href)
 url.searchParams.set('sku',data.id);url.searchParams.set('hand',hand);url.searchParams.set('strategy',ui.strategy.value)
 ui.ablation.hidden=!(data===vision&&hand==='brainco')
 if(!ui.ablation.hidden){
  const r=report[data.id]
  ui.paired.textContent='Stacks / 27 · Prior '+r.prior+' · Off '+r.off+' · On '+r.on
  url.searchParams.set('feedback',ui.reflex.value)
 }else url.searchParams.delete('feedback')
 history.replaceState(null,'',url)
 ui.catalogLink.href='../../?scene=catalog&sku='+encodeURIComponent(data.id)+'&hand='+hand
 if(parent!==window)parent.postMessage({type:'map-selection',url:url.href},location.origin)
 const rgb=data===vision
 ui.example.hidden=!adaptive
 if(vision)ui.example.textContent=vision.cases.some(c=>c.status==='slip')?'Replay a slip':'Replay a miss'
 ui.comparison.hidden=ui.csv.hidden=!adaptive
 ui.summary.textContent=adaptive?'Unflagged stacks / 27 · Fixed → Exact → RGB':'Unflagged stacks by hand'
 ui.download.href=data.id+(rgb?'/rgb':data===adaptive?'/adaptive':'')+'/map.json'
 ui.csv.href=data.id+'/rgb/comparison.csv'
 ui.pair.replaceChildren()
 if(adaptive){
  const header=ui.pair.insertRow()
  ui.geometryLink.hidden=!otherMaps
  for(const name of otherMaps?['Trial','Cylinder','Profile']:['Strategy','Result · offset'])header.insertCell().textContent=name
  for(const [i,[label,d]] of [['Fixed',fixed],['Exact',adaptive],['RGB',vision]].entries()){
   const c=d.cases[chosen.id],row=ui.pair.insertRow()
   const other=otherMaps?.[i],cols=other?[d,other].sort((a,b)=>Number(a.geometry==='profile')-Number(b.geometry==='profile')):[d]
   for(const text of [label,...cols.map(source=>{const v=effective(source.cases[c.id]),audit=check(source,v);return (audit.conflict||v.status==='stack'&&audit.speed?'Review':names[v.status])+' · '+v.error+' mm'})])row.insertCell().textContent=text
   if(d===data)row.className='current'
  }
 }
 ui.sensor.hidden=!rgb;video.hidden=rgb
 $('figcaption').textContent=rgb?'Planner input · simulated RGB':data.transfer?'Task reference · beef can':'Retail clip · retimed'
 if(rgb)ui.sensor.src=data.id+'/rgb/view-'+chosen.seed+'.png'
 ui.slip.textContent=''
 ui.diagnosis.textContent=rgb?'RGB error · pickup '+chosen.pickError+' mm, target '+chosen.targetError+' mm. '+(hand==='brainco'?(chosen.off?'Feedback disabled.':chosen.trigger===null?'No reflex triggered.':'Reflex at '+chosen.trigger+' ms. Without feedback: '+names[chosen.withoutFeedback]+'.'):'Position correction only.'):data===adaptive?'Reads exact simulated item positions before pickup.':'Repeats the original wrist path at every offset.'
 const rate=chosen.peakRate.map((v,i)=>v/drives[hand][i].velocity)
 const effort=chosen.peakEffort.map((v,i)=>v/drives[hand][i].effort)
 const fastest=rate.indexOf(Math.max(...rate)),limit=drives[hand][fastest]
 ui.audit.textContent='Peak drive effort '+Math.round(100*Math.max(...effort))+'% · Peak joint speed '+(rate[fastest]*100).toFixed(1)+'% of URDF limit'
 ui.audit.title=limit.joint+' · '+chosen.peakRate[fastest].toFixed(3)+' / '+limit.velocity+(hand==='dex1'?' m/s':' rad/s')
 ui.audit.style.color=rate[fastest]>1?'#a2360b':'#435970'
 if(rate[fastest]>1)ui.audit.textContent+=' · Review overspeed'
 ui.hands.replaceChildren();ui.matrix.replaceChildren()
 for(const [id,h] of Object.entries(data.hands)){
  const count=d=>d.cases.filter(c=>c.hand===id&&qualified(d,c)).length,btn=document.createElement('button')
  btn.textContent=h.label;btn.append(Object.assign(document.createElement('b'),{textContent:adaptive?[fixed,adaptive,vision].map(count).join(' → '):count(fixed)+' / 27'}))
  btn.className=hand===id?'active':'';btn.onclick=()=>{ui.hand.value=id;ui.hand.onchange()};ui.hands.append(btn)
 }
 const label=t=>ui.matrix.append(Object.assign(document.createElement('small'),{textContent:t}))
 label('g / μ');data.friction.forEach(label)
 for(const mass of [...data.masses_g].sort((a,b)=>a-b)){
  label(mass+' g')
  for(const mu of data.friction){
   const c=find(mass,mu),b=document.createElement('button')
   const audit=check(data,c),review=audit.conflict||c.status==='stack'&&audit.speed
   b.className=(review?'review':c.status)+(chosen.id===c.id?' active':'');b.textContent=review?'Review':names[c.status];b.onclick=()=>select(mass,mu);b.setAttribute('aria-label',mass+' g, friction '+mu+', '+b.textContent);ui.matrix.append(b)
  }
 }
}
function find(mass,mu){return effective(data.cases.find(c=>c.hand===hand&&c.mass===mass&&c.mu===mu&&c.offset===+ui.offset.value))}
function stop(){playing=false;ui.play.textContent='Play'}
function draw(i){
 if(!frames||shown===i)return
 shown=i;ui.time.value=i
 const [poses,points,force]=frames[i],t=i*.04
 poses.forEach(([x,y,z,w,a,b,c],k)=>{models[k].position.set(x,y,z);models[k].quaternion.set(a,b,c,w).normalize()})
 dots.forEach((m,j)=>{m.visible=!!points[j];if(m.visible)m.position.set(...points[j])})
 ui.phase.textContent=['Approach','Close','Lift','Transfer','Lower','Release','Withdraw','Settle'][[.45,.8,1.2,1.9,2.25,2.55,2.9,4].findIndex(end=>t<end)]
 ui.force.textContent=force.toFixed(1)+' N · summed normal force';ui.clock.textContent=t.toFixed(2)+' s'
 if(data===vision){
  const f=chosen.feedback[i]
  ui.slip.textContent='Slip speed '+chosen.speed[i]+' mm/s'+(f?' · '+(f[1]||f[2]?'Grip correction active':'Monitoring'):'')
 }
 if(!video.hidden&&video.readyState>=1&&!video.seeking)video.currentTime=reference(t)
}
function reference(t){const e=data.event;return t<.8?e.start:t<2.55?e.start+(e.release-e.start)*(t-.8)/1.75:e.release+(e.evidenceFrame/60-e.release)*(t-2.55)/.93}
video.onloadedmetadata=()=>{if(data)video.currentTime=reference(Math.max(shown,0)*.04)}
video.onseeked=()=>{if(data&&shown>=0&&video.seekable.length&&video.seekable.end(0)>=reference(shown*.04)&&Math.abs(video.currentTime-reference(shown*.04))>.04)video.currentTime=reference(shown*.04)}
function fail(e){ui.error.textContent=e.message}
async function select(mass,mu,frame=0){
 const ticket=++rev;stop();shown=-1;frames=null;ui.play.disabled=ui.time.disabled=true;ui.title.textContent='Loading trial…';ui.error.textContent=''
 const c=chosen=find(mass,mu);controls()
 try{
 const path=data.id+'/',[links,h,f]=await Promise.all([visuals(hand),read(path+hand+'.json'),read(path+(data===vision?'rgb/':data===adaptive?'adaptive/':'')+(c.off?'off-':'')+c.id+'.json')]);if(ticket!==rev)return
 const tray=data.geometry==='tray',key=data.id
 if((data.geometry==='profile'||tray)&&!sources.has(key))sources.set(key,(await new GLTFLoader().loadAsync(path+(tray?'tray.glb':'can.glb?v=2'))).scene)
 const mask=tray?await read(path+'mask.json'):null
 if(ticket!==rev)return
 geometry(h,f[0][0].length,mask,links);frames=f;ui.time.max=f.length-1
 ui.title.textContent=(data===vision?(c.off?'RGB off · ':'RGB · '):data===adaptive?'Adaptive · ':'Fixed · ')+data.hands[hand].label+' · '+mass+' g · μ '+mu+' · '+c.offset+' mm'
 ui.metrics.innerHTML='<div><small>Peak lift</small><b>'+c.lift+' mm</b></div><div><small>Final offset</small><b>'+c.error+' mm</b></div><div><small>Overlap</small><b>'+c.penetration+' mm</b></div>'
 ui.result.textContent={stack:'Pass · Lifted, transferred and settled within tolerance.',unsettled:'Fail · Carried the item but failed placement or settling checks.',miss:'Fail · Lift was at most 20 mm.',collision:'Rejected · Table contact or excessive overlap.',slip:'Fail · Lifted but lost the required hold.'}[c.status]
 if(data===vision&&c.trigger!==null&&c.lastContact<1200)ui.result.textContent+=' Contact ended at '+c.lastContact+' ms, before transfer.'
 const note=check(data,c)
 if(note.conflict)ui.result.textContent='Review · 1 ms outcome was '+names[c.status]+'. At 0.5 ms it was '+names[note.repeat]+'.'
 else if(note.speed&&c.status==='stack')ui.result.textContent='Review · Stacked with a joint overspeed. Excluded from the pass count.'
 ui.play.disabled=ui.time.disabled=ui.reflex.disabled=false;draw(frame)
 }catch(e){if(ticket===rev)fail(e)}
}
ui.reflex.value=new URLSearchParams(location.search).get('feedback')==='off'?'off':'on'
ui.reflex.onchange=()=>select(chosen.mass,chosen.mu,Math.max(0,shown))
ui.strategy.onchange=()=>{
 data=ui.strategy.value==='vision'?vision:ui.strategy.value==='adaptive'?adaptive:fixed
 select(chosen.mass,chosen.mu,Math.max(0,shown))
}
ui.example.onclick=async()=>{
 const example=['slip','miss'].map(status=>vision.cases.find(c=>c.status===status&&c.hand==='brainco')||vision.cases.find(c=>c.status===status)).find(Boolean)
 if(!example)return
 stop();ui.reflex.value="on";hand=example.hand;ui.strategy.value='vision';data=vision;ui.offset.value=String(example.offset)
 ui.rgb.checked=true;ui.rgb.onchange()
 const ticket=rev+1
 await select(example.mass,example.mu)
 if(ticket===rev&&frames)ui.play.click()
}
ui.offset.onchange=()=>select(chosen.mass,chosen.mu)
ui.time.oninput=()=>{stop();draw(+ui.time.value)}
ui.play.onclick=()=>{if(playing)return stop();if(shown===frames.length-1)draw(0);begin=performance.now()-shown*40;playing=true;ui.play.textContent='Pause'}
renderer.setAnimationLoop(now=>{if(playing){const i=Math.min(frames.length-1,Math.max(0,Math.floor((now-begin)/40)));draw(i);if(i===frames.length-1)stop()}renderer.render(scene,camera)})
async function boot(){
 ;[report,drives,checks]=await Promise.all([read("feedback.json"),read('drives.json'),read('checks.json')])
 for(const id of await read('catalog.json?v=5')){const d=await read(id+'/map.json');ui.sku.add(new Option(id==='cat-can'?'Original can · baseline':id==='beef-profile'?'Fancy Feast · Beef Pâté':id==='beef-pate'?'Beef · Cylinder':d.name,id))}
 const requested=new URLSearchParams(location.search).get('sku')
 if([...ui.sku.options].some(o=>o.value===requested))ui.sku.value=requested
 ui.sku.onchange=async()=>{const sku=ui.sku.value; ++rev;ui.play.disabled=ui.time.disabled=ui.reflex.disabled=true
 ui.catalogLink.href='../../?scene=catalog&sku='+encodeURIComponent(sku)
 const multi=sku!=='cat-can',keep=multi&&adaptive&&chosen
 stop()
 const maps=id=>Promise.all(['','adaptive/','rgb/'].map(path=>read(id+'/'+path+'map.json')))
 const [pair,other]=multi?await Promise.all([maps(sku),!['beef-pate','beef-profile'].includes(sku)?null:maps(sku==='beef-profile'?'beef-pate':'beef-profile')]):[[await read(sku+'/map.json')],null]
 if(ui.sku.value!==sku)return
 otherMaps=other
 ;[fixed,adaptive,vision]=pair
 if(!keep||!fixed.masses_g.includes(keep.mass)){
 const strategy=chosen&&multi?ui.strategy.value:query.get('strategy')
 ui.strategy.value=!vision?'fixed':['fixed','adaptive','vision'].includes(strategy)?strategy:'vision'
 data=ui.strategy.value==='vision'?vision:ui.strategy.value==='adaptive'?adaptive:fixed
 const preferred=hand||query.get('hand')
 hand=Object.hasOwn(data.hands,preferred)?preferred:'dex3';ui.offset.replaceChildren();data.offsets_mm.forEach(o=>ui.offset.add(new Option((o>0?'+':'')+o+' mm',o)));ui.offset.value=adaptive?'10':'0';ui.download.href=data.id+'/map.json'
 }else data=ui.strategy.value==='vision'?vision:ui.strategy.value==='adaptive'?adaptive:fixed
 ui.spec.textContent='Ø '+data.diameter_mm+' × '+data.height_mm+' mm · Assumed dimensions, mass and friction. Scores apply to this grasp and test rig only.'
 ui.ident.textContent=data.transfer?'Shelf SKU · transferred task':multi?'Likely match · estimated mass':'Generic baseline'
 if(multi)ui.spec.textContent='Ø 66.04 × 36.83 mm · 95.25 g estimated sealed. 85.05 g excludes packaging. 100 g tests sensitivity. Friction is assumed. Final offsets are horizontal. Only BrainCo uses slip feedback.'
 if(data.transfer)ui.spec.textContent='Beef stacking task transferred to the blue shelf can. Same geometry, estimated mass and friction sweep.'
 if(data.geometry==='tray')ui.spec.textContent='Intact twin tray · 94 × 80 × 29 mm. Flat stacking transfer. Estimated gross mass, friction and taper. Orientation tolerance 10°.'
 if(keep&&data.masses_g.includes(keep.mass))return select(keep.mass,keep.mu,Math.max(0,shown))
 await select(data.masses_g[0],data.friction.at(-1))}
 await ui.sku.onchange()
}
boot().catch(fail)
