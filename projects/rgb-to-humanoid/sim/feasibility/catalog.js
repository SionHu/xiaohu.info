import {inventory} from './inventory.js?v=34'
import {references,packageMesh} from './packages.js?v=34'
import {bagMesh,bags} from './bags.js?v=34'
import {comparison} from "./compare.js?v=34"
import * as T from 'three'
import {OrbitControls} from '../OrbitControls.js'
import {GLTFLoader} from '../objects/GLTFLoader.js'
const ui=Object.fromEntries([...document.querySelectorAll('[id]')].map(x=>[x.id,x]))
const scene=new T.Scene(),cam=new T.PerspectiveCamera(35,1,.01,20)
const renderer=new T.WebGLRenderer({canvas:document.querySelector('canvas'),alpha:true,antialias:true,preserveDrawingBuffer:true})
renderer.setPixelRatio(Math.min(2,devicePixelRatio))
const orbit=new OrbitControls(cam,renderer.domElement)
orbit.enablePan=false;orbit.minDistance=1.3;orbit.maxDistance=9;orbit.autoRotateSpeed=2
const render=()=>renderer.render(scene,cam)
orbit.addEventListener('change',render)
new ResizeObserver(([{contentRect:{width:w,height:h}}])=>{
 renderer.setSize(w,h,false);cam.aspect=w/h;cam.updateProjectionMatrix();reset()
}).observe(renderer.domElement)
scene.add(new T.HemisphereLight(0xffffff,0xcad4e1,1.85))
for(const [x,y,z,p] of [[3,6,3,1.9],[-4,2,-4,1.3]]){
 const l=new T.DirectionalLight(0xffffff,p);l.position.set(x,y,z);scene.add(l)
}
let group,object,bounds,points,id,nonce=0,wire=false,box=false,mask=false,items=[]
function reset(){cam.position.set(...(id==='petites'?[.24,1,.62]:[.25,.44,1])).normalize().multiplyScalar(2.9/Math.min(1,cam.aspect));orbit.update();render()}
ui.reset.onclick=reset
ui.rear.onclick=()=>{
 if(orbit.autoRotate)ui.spin.click()
 cam.position.set(...(id==='petites'?[.2,-1,.5]:[0,.085,-1])).normalize().multiplyScalar(2.15/Math.min(1,cam.aspect))
 orbit.update();render()
}
function toggle(){
 ui.spin.setAttribute('aria-pressed',orbit.autoRotate)
 ui.grasp.setAttribute('aria-pressed',mask)
 ui.box.setAttribute('aria-pressed',box)
 ui.surface.setAttribute('aria-pressed',!wire);ui.wire.setAttribute('aria-pressed',wire)
 if(!object)return
 object.traverse(m=>{if(m.isMesh)[].concat(m.material).forEach(mat=>mat.wireframe=wire)})
 bounds.visible=box;if(points)points.visible=mask;render()
}
ui.spin.onclick=()=>{orbit.autoRotate=!orbit.autoRotate;renderer.setAnimationLoop(orbit.autoRotate?()=>orbit.update():null);toggle()}
ui.box.onclick=()=>{box=!box;toggle()}
ui.grasp.onclick=()=>{mask=!mask;toggle()}
ui.wire.onclick=()=>{wire=true;toggle()}
ui.surface.onclick=()=>{wire=false;toggle()}
async function read(path){const r=await fetch(path+(path.endsWith('map.json')?'?rig=3':''));if(!r.ok)throw Error('Could not load '+path);return r}
async function json(path){return (await read(path)).json()}
function canMesh(text,baseline){
 const vertices=[],indices=[]
 for(const line of text.split('\n')){
  const [type,...args]=line.trim().split(/\s+/)
  if(type==='v')vertices.push(args.map(Number))
  if(type==='f')indices.push(...args.map(v=>Number(v.split('/')[0])-1))
 }
 const g=new T.BufferGeometry()
 g.setAttribute('position',new T.Float32BufferAttribute(vertices.flat(),3));g.setIndex(indices);g.rotateX(-Math.PI/2)
 const geo=g.toNonIndexed();g.dispose();geo.computeVertexNormals();geo.computeBoundingBox()
 const pos=geo.attributes.position,norm=geo.attributes.normal,uv=[],h=geo.boundingBox.max.y*2
 for(let i=0;i<pos.count;i++){
  let u=Math.atan2(pos.getX(i),pos.getZ(i))/(2*Math.PI)+.5
  if(i%3&&Math.abs(u-uv[2*(i-i%3)])>.5)u+=u<.5?1:-1
  uv.push(u,Math.abs(norm.getY(i))>.9?.99:pos.getY(i)/h+.5)
 }
 geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2))
 const c=document.createElement('canvas');c.width=2048;c.height=400
 const a=c.getContext('2d')
 for(const [col,y,hh] of [['#d6a656',0,400],[baseline?'#27587c':'#9f2634',27,346],['#fff2d9',73,175],['#f3cc7d',16,5],['#f3cc7d',377,5]]){
  a.fillStyle=col;a.fillRect(0,y,2048,hh)
 }
 a.textAlign='center'
 for(const x of [0,1024,2048]){
  a.fillStyle='#263448';a.font='italic bold 90px Georgia';a.fillText(baseline?'Retail baseline':'Fancy Feast',x,167)
  a.font='600 33px system-ui';a.fillText(baseline?'C Y L I N D E R':'G R A V Y   L O V E R S',x,222)
  a.fillStyle='white';a.font='600 45px system-ui';a.fillText(baseline?'TEST CAN':'BEEF PÂTÉ   /   3 OZ',x,325)
 }
 const map=new T.CanvasTexture(c);map.colorSpace=T.SRGBColorSpace;map.wrapS=T.RepeatWrapping
 return new T.Mesh(geo,new T.MeshStandardMaterial({map,roughness:.48,metalness:.13}))
}
function rows(el,pairs){
 el.replaceChildren()
 for(const [k,v] of pairs)for(const [tag,text] of [['dt',k],['dd',v]])el.append(Object.assign(document.createElement(tag),{textContent:text}))
}
function link(label,path,download=false){
 if(!path)return
 const a=document.createElement('a');a.textContent=label;a.href=path;if(download)a.download='';else{a.target='_blank';a.rel='noopener'}ui.files.append(a)
}
function list(){
 const q=ui.search.value.trim().toLowerCase()
 const matches=items.filter(x=>[x.name,x.id,x.upc_candidate,x.group,x.source].join(' ').toLowerCase().includes(q))
 ui.count.textContent=matches.length+' models';ui.list.replaceChildren();ui.picker.replaceChildren()
 let prev
 for(const x of matches){
  if(prev!==x.group)ui.list.append(Object.assign(document.createElement('h3'),{textContent:x.group}))
  prev=x.group
  const b=document.createElement('button'),img=new Image()
  img.alt='';img.onerror=()=>img.hidden=true;img.src=x.id==='p123'?'p123/label.jpg':x.group==='Packaged goods'?x.id+(x.id==='p010'?'/label.jpg':'/front.jpg'):'thumbs/'+x.id+'.webp'
  b.setAttribute('aria-pressed',id===x.id);b.append(img,document.createTextNode(x.name))
  b.onclick=()=>choose(x);ui.list.append(b);ui.picker.add(new Option(x.name,x.id,false,x.id===id))
 }
 if(!matches.length)ui.list.textContent='No matches. Clear your search to see all models.'
 return matches
}
ui.search.oninput=()=>{const m=list();if(m.length&&!m.some(x=>x.id===id))choose(m[0])}
ui.picker.onchange=()=>choose(items.find(x=>x.id===ui.picker.value))
function dispose(node){node?.traverse(o=>{o.geometry?.dispose();for(const m of [].concat(o.material||[])){m.map?.dispose();m.dispose()}})}
const query=new URLSearchParams(location.search)
const collection=query.get('collection')
ui.hand.value=['dex1','dex3','brainco'].includes(query.get('hand'))?query.get('hand'):'dex3'
const scores=new Map()
const audit=json('fidelity.json')
const checks=json('checks.json?rig=3')
async function updateHand(){
 const x=items.find(item=>item.id===id),hand=ui.hand.value
 if(!x)return
 const label=ui.hand.selectedOptions[0].textContent
 const url=new URL(location.href);url.searchParams.set('sku',id);url.searchParams.set('hand',hand)
 history.replaceState(null,'',url)
 if(parent!==window)parent.postMessage({type:'catalog-selection',url:url.href},location.origin)
 if(x.group==='Packaged goods'){
  ui.action.textContent='Explore grasp trials';ui.action.href='../../?scene=retail&mode=affordance&sku='+id+'&hand='+hand
  ui.score.textContent='Loading results…'
  const {cases}=await json(id+'/trials/map.json')
  const rows=cases.filter(c=>c.hand===hand)
  if(id===x.id&&hand===ui.hand.value)ui.score.textContent=label+' · '+rows.filter(c=>c.lifted).length+' lifted · '+rows.filter(c=>c.decision==='placed').length+' placed · '+rows.filter(c=>c.flag).length+' review / '+rows.length
  return
 }
 ui.action.textContent=x.scan?'Open kitchen with '+label:'View '+label+' feasibility'
 ui.action.href=(x.scan?'../../?scene=kitchen&assets=models':'../../?scene=feasibility&sku='+encodeURIComponent(id))+'&hand='+hand
 if(bags[id]){
  ui.action.textContent='Compare all hands'
  ui.score.textContent='Loading results…'
  const groups=id==='p062'?[await json(id+'/results.json')]:await Promise.all([json(id+'/results.json'),json(id+'/revised/results.json')])
  const metric=fn=>groups.map(rows=>rows.filter(c=>c.hand===hand&&fn(c)).length).join(' → ')
  if(id===x.id&&ui.hand.value===hand)ui.score.textContent=label+(id==='p123'?' · Original → dual support':' · Original hands')+' · Lifted '+metric(c=>c.lifted)+' · Placed '+metric(c=>c.decision==='placed')+' / 27 · Review '+metric(c=>c.decision==='review')
  return
 }
 if(x.scan){ui.score.textContent='No hand trials for this scan.';return}
 ui.score.textContent='Loading hand results…'
 try{
  if(!scores.has(id))scores.set(id,id==='cat-can'?Promise.resolve(x):json(id+'/rgb/map.json'))
  const [result,reviews]=await Promise.all([scores.get(id),checks])
  if(id!==x.id||ui.hand.value!==hand)return
  const trials=result.cases.filter(c=>c.hand===hand)
  const flags=reviews[id][id==='cat-can'?'fixed':'rgb']
  const passed=trials.filter(c=>c.status==='stack'&&!flags[c.id].speed&&!flags[c.id].conflict).length
  ui.score.textContent=label+' · '+passed+'/'+trials.length+' unflagged stacks · '+(id==='cat-can'?'Fixed':'RGB')
 }catch{if(id===x.id)ui.score.textContent='Hand results unavailable'}
}
ui.hand.onchange=updateHand
async function choose(x){
 const ticket=++nonce;id=x.id;list();ui.compareHands.hidden=!!x.scan||x.group==='Packaged goods';ui.compareHands.disabled=false
 updateHand()
 if(group){scene.remove(group);dispose(group)}object=points=group=null;render()
 ui.msg.textContent='Loading mesh…';ui.name.textContent=x.name;ui.files.replaceChildren();ui.geo.replaceChildren();ui.meta.replaceChildren();ui.notes.textContent=''
 if(!x.scan&&!query.has('audit')){
  const record=(await audit)[id]
  if(ticket!==nonce)return
  const minScore=Math.min(...Object.values(record.views).map(v=>v.silhouetteIoU))
  link('Mesh check · '+Object.keys(record.views).length+' views · '+Math.round(100*minScore)+'% min silhouette overlap','fidelity.json')
 }
 if(bags[id]||x.group==='Packaged goods'){
  const preview=x.group==='Packaged goods'
  ui.rear.hidden=false;ui.rear.textContent='Rear view';ui.grasp.hidden=true
  ui.badge.textContent='MuJoCo · Deformable volume'
  ui.code.textContent=id.toUpperCase()+' · Single-hand transfer'
  ui.props.textContent='Simulation inputs'
  const first=preview?null:await json(id+'/0.json')
  if(ticket!==nonce)return
  object=preview?packageMesh(id):bagMesh(id);object.userData.repaint=render;if(first)object.userData.update(first[0][1])
  if(id!=='p046')object.rotation.x=-Math.PI/2
  const bb=new T.Box3().setFromObject(object,true),size=bb.getSize(new T.Vector3()),center=bb.getCenter(new T.Vector3())
  object.position.sub(center);group=new T.Group();group.add(object)
  bounds=new T.Box3Helper(bb.clone().translate(center.negate()),0x176bc7);group.add(bounds)
  group.scale.setScalar(1/size.y);scene.add(group)
  if(preview){
   ui.badge.textContent=id==='p046'?'MuJoCo · Rigid carton':'MuJoCo · Passive tie';ui.code.textContent=id.toUpperCase()
   ui.props.textContent='Product details'
   rows(ui.geo,[['Listed envelope',x.dimensions],['Photos',id==='p046'?6:2]])
   rows(ui.meta,[['Contents',x.mass],['Simulated mass',id==='p010'?'140.61 g':'483.59 g'],['Physics','Not calibrated']])
   ui.notes.textContent=x.note+(id==='p010'?' Estimated 96 mm stack with a two-axis tied wrapper. No crushing model.':' Simulation includes an assumed 30 g carton.')
   link('Trials CSV',id+'/trials/results.csv',true)
   link('Dimensions',x.source);link('Video',x.video)
   if(id==='p046')link('Kroger photos','https://www.kroger.com/product/images/xlarge/front/0002409407034')
   ui.msg.textContent='';toggle();reset();if(query.has('audit'))window.catalogForAudit={id,model:object};return
  }
  rows(ui.geo,[['Envelope',x.dimensions],['Nodes',90],['Tetrahedra',240]])
  rows(ui.meta,[['Mass',x.mass+' g'],['Effective stiffness',x.young+' kPa'],['Friction μ','0.15, 0.35, 0.65']])
  ui.notes.textContent=x.note+' Front and rear views from Chewy’s 5 lb listing. Estimated gussets and folds follow the original elastic volume.'
  if(id==='p123'){link('Chewy · 5 lb','https://www.chewy.com/supreme-source-grain-free-chicken/dp/2935990');link('Front',id+'/label.jpg');link('Rear',id+'/back.jpg')}
  if(id==='p062'){
   ui.notes.textContent=x.note+' Front and rear photos wrap an estimated curved surface. Trials uses 90 nodes. Heatmap also tests 105 nodes with reinforced ends. Both are uncalibrated. Film and trapped air are unresolved.'
   link('Source record','inventory.json');link('Front',id+'/label.jpg');link('Rear',id+'/back.jpg');link('Heatmap','../../?scene=retail&mode=affordance&sku=p062')
  }
  link('Product',x.product);link('Video '+x.time,x.video);if(id==='p062')link('Original CSV','p062/results.csv',true);else link('Paired CSV',id+'/revised/comparison.csv',true)
  ui.msg.textContent='';toggle();reset();if(query.has('audit'))window.catalogForAudit={id,model:object};return
 }
 const tray=x.geometry==='tray',profile=x.geometry==='profile',scan=!!x.scan,path=scan?'../objects/'+x.scan+'.glb':id+(tray?'/tray.glb':profile?'/can.glb?v=2':'/can.obj')
 ui.rear.hidden=!(tray||profile);ui.rear.textContent=tray?'Underside':'Rear view'
 ui.badge.textContent=scan?'HOT3D · Reference scan':x.product_url?'Likely match · Estimated mass':'Simulation baseline'
 ui.code.textContent=scan?'Object '+x.scan:x.upc_candidate?'Candidate UPC '+x.upc_candidate:id
 ui.grasp.hidden=scan;ui.props.textContent=scan?'Model details':'Simulation inputs'
 try{
 const [obj,region]=await Promise.all([(scan||profile||tray)?new GLTFLoader().loadAsync(path).then(r=>r.scene):read(path).then(r=>r.text()).then(s=>canMesh(s,!x.product_url)),scan?null:json(id+'/mask.json')])
 if(ticket!==nonce){dispose(obj);return}
 object=obj;group=new T.Group();group.add(obj)
 const bb=new T.Box3().setFromObject(obj,true),dims=bb.getSize(new T.Vector3()),size=Math.max(...dims.toArray())
 const center=bb.getCenter(new T.Vector3());obj.position.sub(center)
 let tris=0
 obj.traverse(m=>{if(m.isMesh){tris+=(m.geometry.index||m.geometry.attributes.position).count/3;m.material.side=T.DoubleSide}})
 bounds=new T.Box3Helper(bb.clone().translate(center.clone().negate()),0x176bc7);group.add(bounds)
 if(region){
  const p=region.samples.map(([x,y,z])=>new T.Vector3(x,z,-y).multiplyScalar(1.007))
  points=new T.Points(new T.BufferGeometry().setFromPoints(p),new T.PointsMaterial({color:0x008f80,size:4,sizeAttenuation:false}));group.add(points)
 }
 group.scale.setScalar(1/size);scene.add(group)
 const mm=n=>+(n*1000).toFixed(2)+' mm'
 rows(ui.geo,[...(scan||tray?[['Width',mm(dims.x)],['Depth',mm(dims.z)]]:[['Diameter',mm(dims.x)]]),...(profile?[['Wall Ø',x.wall_mm+' mm'],['Foot Ø',x.foot_mm+' mm']]:[]),['Height',mm(dims.y)],['Triangles',tris.toLocaleString('en-US')],['File',scan||tray?'GLB · textured':profile?'GLB · profiled':'OBJ · cylinder']])
 if(scan){
  rows(ui.meta,[['Scale','Source mesh'],['Mass','Unknown'],['Hand trials','Not tested']])
  ui.notes.textContent='Dimensions are the scan’s axis-aligned bounds. The kitchen scene scales this visual model to a separate collision proxy. Credit: Meta Platforms Technologies.'
  link('Download GLB',path,true);link('License','../objects/HOT3D-LICENSE.txt');link('Credits','../objects/CREDITS.txt')
 }else{
  rows(ui.meta,[['Mass · estimated',x.masses_g[0]+' g'],['Mass sweep',x.masses_g.join(' / ')+' g'],['Hand friction μ',x.friction.join(' / ')],['Grasp samples',region.samples.length],['Solver','MuJoCo '+x.engine]])
  ui.notes.textContent=(x.mass_notes||x.source).replace(/\.$/, '')+'. Label artwork is illustrative. Rim and lid details are omitted.'
  if(tray){
   ui.notes.textContent='Ocean Whitefish with Tomato in Gravy · likely shelf match. The foil comes from Kroger. Two rigid tubs, rims and connector share the collision outline. Taper, underside and rim details are estimated. '+x.mass_notes
   link('Foil photo',id+'/front.jpg');link('Image selection',id+'/selection.json')
   link('Grasp candidates',id+'/planner.json')
  }
  if(profile){
   if(x.transfer){
    ui.notes.textContent='Likely shelf match at 5 s. OCR selected Chewy artwork. Rear arrangement and can profile are estimated. '+x.mass_notes
    link('Selected front',id+'/front.jpg')
    link('Ingredients',id+'/panel.jpg')
    link('Image selection',id+'/selection.json')
    link('Label sources',id+'/label.json')
   }else{
   ui.notes.textContent='Front label projected from a Walmart product photo. Rear layout reconstructed from Chewy artwork. No verified rear photo. Wall, foot, lid and rim are estimated. Pull tab and grooves are visual only. '+x.mass_notes
   link('Front · Walmart',x.photo)
   link('Panel · Chewy','https://www.chewy.com/fancy-feast-gravy-lovers-beef-feast/dp/1187662')
   link('Label sources',id+'/label.json')
   }
  }
  link(profile||tray?'Download GLB':'Download OBJ',path,true);link('Grasp mask',id+'/mask.json',true);link('Metadata',id+'/map.json',true);link('Dimensions',x.dimensions_source);link('Mass source',x.gross_proxy_source);link('Retailer',x.product_url)
 }
 ui.msg.textContent='';toggle();reset();if(query.has('audit'))window.catalogForAudit={id,model:object}
 }catch(e){if(ticket===nonce)ui.msg.textContent=e.message}
}
async function boot(){
 items=collection==='kitchen'?[]:[...Object.entries(bags).map(([id,x])=>({...x,id,group:'Flexible packages'})),{...await json('beef-profile/map.json'),group:'Rigid packages',name:'P118 · Fancy Feast Beef'},...references]
 if(collection!=='kitchen'){
  items=inventory.map(row=>{
   const model=items.find(item=>item.id===row.id)
   if(!model||!row.tested)throw Error('Missing or mismatched model for '+row.name)
   return {...model,limitation:row.limitation}
  })
 }
 if(collection==='kitchen')document.querySelector('h1').textContent='Kitchen objects'
 if(collection!=='retail')for(const [scan,name] of [['12','Tomato sauce'],['11','Parmesan'],['18','Orange juice'],['17','Milk'],['01','Black holder'],['19','Green flask']])items.push({id:'hot3d-'+scan,name,scan,group:'Kitchen reference'})
 choose(items.find(x=>x.id===new URLSearchParams(location.search).get('sku'))||items[0])
}
boot().catch(e=>ui.msg.textContent=e.message)
comparison(()=>{if(bags[id]){window.top.location.href=ui.action.href;return null}return {sku:id,name:items.find(x=>x.id===id).name,strategy:'vision',offset:0,frame:29}})
