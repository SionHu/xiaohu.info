import {targetMesh,replayMesh} from './packageRig.js'
import {inventory} from './inventory.js?v=34'
import * as T from 'three'
import {OrbitControls} from '../OrbitControls.js'
import {flexSurface} from './flexSurface.js'
import {createRig,read,visuals} from './rig.js?v=34'
const $=id=>document.getElementById(id)
const params=new URLSearchParams(location.search)
const model=params.get('physics')==='discovery'?'discovery':'pillow'
const sku=['p010','p046'].includes(params.get('sku'))?params.get('sku'):'p062'
const stock=sku!=='p062',last=stock?104:74
const dir=stock?sku+'/trials/':'p062/'+model+'/',names={dex1:'Dex1',dex3:'Dex3',brainco:'BrainCo'}
const colors={placed:'#008267',lift:'#dc930a',fail:'#c85849',review:'#8064bc',overlap:'#993344'}
const labels={placed:'Placed',lift:'Lift only',fail:'No lift',review:'Review',overlap:'Overlap'}
const placed=c=>c.decision==='placed'
const lifted=c=>c.lifted&&c.decision!=='overlap'
const grade=rows=>rows.some(placed)?'placed':rows.some(lifted)?'lift':rows.some(c=>c.flag)?'review':rows.some(c=>c.decision==='overlap')?'overlap':'fail'
const report=e=>{$('problem').textContent='Could not load simulation data. '+e.message;console.error(e)}
function surface(mesh,sites,select){
 const scale=sku==='p046'?.60:sku==='p010'?.9:1
 const height=sku==='p046'?.0915:sku==='p010'?.149:.172
 const box=$('surface'),canvas=box.querySelector('canvas')
 const scene=new T.Scene(),cam=new T.PerspectiveCamera(36,1,.01,4)
 const renderer=new T.WebGLRenderer({canvas,antialias:true})
 renderer.setPixelRatio(Math.min(2,devicePixelRatio))
 renderer.setClearColor(0xf0f1f2)
 const draw=()=>renderer.render(scene,cam)
 const orbit=new OrbitControls(cam,canvas)
 orbit.enablePan=false;orbit.minDistance=.28;orbit.maxDistance=1.4
 cam.up.set(0,0,1)
 function reset(){orbit.target.set(0,0,height);cam.position.set(.18*scale,-.64*scale,height+.068*scale);orbit.update();draw()}
 $('home').onclick=reset
 orbit.addEventListener('change',draw)
 new ResizeObserver(()=>{
  cam.aspect=box.clientWidth/box.clientHeight
  renderer.setSize(box.clientWidth,box.clientHeight,false)
  cam.updateProjectionMatrix();draw()
 }).observe(box)
 const bag=stock?targetMesh(mesh):flexSurface(mesh,true)
 scene.add(bag,new T.HemisphereLight(0xffffff,0xd6d9dd,1.8))
 const light=new T.DirectionalLight(0xffffff,2)
 light.position.set(-.5,-.45,1);scene.add(light)
 // Compute smooth, localized patches on both faces in the reference mesh.
 const values=sites.map(()=>new T.Color())
 for(const part of bag.children){
  part.material=new T.ShaderMaterial({
   side:T.DoubleSide, uniforms:{heat:{value:values},targets:{value:sites.flatMap(s=>s.pair.map(p=>new T.Vector3(...p))) }},
   vertexShader:'varying vec3 pos,n;void main(){pos=position;n=normalMatrix*normal;gl_Position=projectionMatrix*modelViewMatrix*vec4(pos,1.);}',
   fragmentShader:`uniform vec3 heat[10],targets[20];varying vec3 pos,n;
    void main(){vec3 col=vec3(.62,.65,.67);float best=.031;
    for(int i=0;i<10;i++){
     float d=min(distance(pos,targets[2*i]),distance(pos,targets[2*i+1]));
     if(d<best){best=d;col=mix(heat[i],vec3(.62,.65,.67),smoothstep(.012,.031,d));}
    }
    gl_FragColor=vec4(col*(.64+.36*abs(dot(normalize(n),normalize(vec3(-.45,.6,1.))))),1.);
    #include <colorspace_fragment>
    }`})
 }
 const pins=[]
 sites.forEach((s,i)=>s.pair.forEach(p=>{
  const marker=new T.Mesh(new T.SphereGeometry(.006*scale,24,12),new T.MeshBasicMaterial())
  marker.position.set(...p);marker.userData.index=i
  pins.push(marker);scene.add(marker)
 }))
 const ray=new T.Raycaster()
 function hit(e){
  const r=canvas.getBoundingClientRect()
  ray.setFromCamera(new T.Vector2((e.clientX-r.left)/r.width*2-1,1-(e.clientY-r.top)/r.height*2),cam)
  const first=ray.intersectObjects([bag,...pins],true)[0]
  if(!first)return -1
  if(first.object!==bag&&first.object.userData.index!=null)return first.object.userData.index
  return pins.findIndex(m=>m.position.distanceTo(first.point)<.029)>>1
 }
 let start
 canvas.onpointerdown=e=>{start=[e.clientX,e.clientY]}
 canvas.onpointermove=e=>{const i=hit(e);canvas.style.cursor=i>=0?'pointer':'grab';canvas.title=sites[i]?.name||''}
 canvas.onpointerup=e=>{
  if(!start||Math.hypot(e.clientX-start[0],e.clientY-start[1])>5)return
  const i=hit(e);if(i>=0)select(i)
 }
 reset()
 return (grades,selected)=>{
  grades.forEach((g,i)=>values[i].set(colors[g]))
  pins.forEach(m=>{
   const on=m.userData.index===selected
   m.material.color.set(on?0x112d34:0xffffff);m.scale.setScalar(on?1.65:1)
  })
  draw()
 }
}
async function init(){
 for(const item of inventory.filter(r=>['p010','p046','p062'].includes(r.id)))$('package').add(new Option(item.name,item.id))
 $('package').value=sku
 $('package').onchange=()=>{const url=new URL(location.href);url.search='?sku='+$('package').value+'&hand='+hand;location.replace(url)}
 const [original,rounded,tools,surfaces]=stock?
  [null,await read(dir+'map.json'),null,await read('fidelity.json')]:
 await Promise.all([read('p062/discovery/map.json'),read('p062/pillow/map.json'),read('p062/revised/rig.json'),read('p062/surfaces.json')])
 const {cases,sites,engine}=stock||model==='pillow'?rounded:original
 const mesh=stock?surfaces[sku]:surfaces[model]
 $('time').max=last
 if(stock){
  $('model').parentElement.hidden=true
  document.querySelector('header .note').textContent=(sku==='p046'?'483.59 g · Box':'140.61 g · Flexible tie')+' · Stock hands'
  const csv=document.querySelector('header [download]')
  csv.href=dir+'results.csv';csv.textContent='Trials CSV ↓'
  const link=document.querySelector('header a[target]')
  link.href='../../?scene=catalog&sku='+sku;link.textContent='View SKU ↗'
  $('paired').closest('details').hidden=true
  const notes=document.querySelector('footer details:last-child')
  notes.innerHTML='<summary>Sampling, scoring and limits</summary><p>'+ (sku==='p010'?'Rigid cake stack and passive two-axis wrapper joint. The listed shipping envelope includes loose packaging. The 96 mm stack is estimated from the front view. No crush or tear model.':'Rigid 132 × 79 × 183 mm carton. The mass includes 453.59 g of pasta and an estimated 30 g carton. No internal shifting or cardboard buckling.')+'</p><p>Ten targets, three friction values and three offsets. Wrist rigs use stock collision meshes and no attachment. A blocked approach triggers withdrawal. Placement requires two loaded links with over 20 mm clearance for 145 of 160 samples during a 240 mm transfer, under 2 mm penetration, less than 25 mm final error, upright alignment above 0.97, release within 5 mm of the deck and final object speeds below 0.1 m/s or rad/s. Review excludes joint overspeed and disagreements at 1 and 0.5 ms. Video is for context. These trials do not certify hardware.</p>'
 }else{
 sites.forEach((s,i)=>s.pair=mesh.targets[i].map(v=>v.p))
 $('model').value=model
 $('model').onchange=()=>{
  const url=new URL(location.href)
  url.searchParams.set('physics',$('model').value)
  url.searchParams.set('frame',$('time').value)
  location.replace(url)
 }

 if(sites.length!==10||cases.length!==270||original.cases.length!==rounded.cases.length)throw Error('Incomplete sweep')
 const key=['id','hand','site','mu','offset','side','height','x']
 if(original.cases.some((c,i)=>key.some(k=>c[k]!==rounded.cases[i][k])))throw Error('Unpaired test conditions')
 const common=c=>c.minSignedVolumeRatio<=0||Math.max(c.rate,c.repeatRate)>1||c.status!==c.repeat
 for(const [key,name] of Object.entries(names)){
  const row=$('paired').insertRow()
  row.insertCell().textContent=name
  for(const predicate of [lifted,placed,c=>c.flag,common]){
   row.insertCell().textContent=[original,rounded].map(d=>d.cases.filter(c=>c.hand===key&&predicate(c)).length).join(' → ')
  }
 }
 $('sideStats').textContent='Side approaches requiring review · '+[original,rounded].map(d=>d.cases.filter(c=>c.side&&c.flag).length).join(' → ')+' of 108. Review cases do not establish hardware failure.'
 }
 $('time').value=params.get('frame')??(stock?37:17)
 if(sites.length!==10||cases.length!==270)throw Error('Incomplete sweep')
 const query=new URLSearchParams(location.search)
 let hand=Object.hasOwn(names,query.get('hand'))?query.get('hand'):'brainco'
 function best(key){
  const scores=sites.map((s,i)=>{
   const rows=cases.filter(c=>c.hand===key&&c.site===i)
   // Lexicographic order with exactly nine trials per site.
   return {i,rows,score:100*rows.filter(placed).length+10*rows.filter(lifted).length-rows.filter(c=>c.flag).length}
  })
  const {rows}=scores.sort((a,b)=>b.score-a.score)[0]
  const rank=c=>(placed(c)?4:lifted(c)?3:c.flag?0:1)*10000+c.held*10-Math.abs(c.offset)-c.error
  return rows.sort((a,b)=>rank(b)-rank(a))[0]
 }
 const preferred=best(hand)
 let site=Number(query.get('site')??preferred.site)
 if(!Number.isInteger(site)||!sites[site])site=4
 let mu=Number(query.get('mu')??preferred.mu),offset=Number(query.get('offset')??preferred.offset)
 if(![.15,.35,.65].includes(mu))mu=.65
 if(![-10,0,10].includes(offset))offset=0
 $('best').onclick=()=>{
  const c=best(hand)
  site=c.site;mu=c.mu;offset=c.offset;update()
 }
 const paint=surface(mesh,sites,i=>{site=i;update()})
 const edges=stock?null:mesh.targets.map(pair=>pair.map(({face,w})=>vertices=>{
  const p=new T.Vector3()
  face.forEach((j,i)=>p.addScaledVector(new T.Vector3(...vertices[j]),w[i]))
  return p
 }))
 const overview=$('overview')
 overview.innerHTML='<tr><th>Target</th><th>Dex1</th><th>Dex3</th><th>BrainCo</th></tr>'
 sites.forEach((s,i)=>{
  const row=overview.insertRow()
  row.insertCell().textContent=s.name
  for(const key of Object.keys(names)){
   const group=cases.filter(c=>c.hand===key&&c.site===i)
   const b=document.createElement('button')
   b.className=grade(group)
   b.textContent=[group.filter(placed).length,group.filter(lifted).length,group.filter(c=>c.flag).length].join(' / ')
   b.onclick=()=>{site=i;hand=key;update();overview.closest('details').open=false;window.scrollTo(0,0)}
   row.insertCell().append(b)
  }
 })
 const rigs={},stage=$('stage'),wire=$('wire')
 async function build(h){
  const [links,hulls]=await Promise.all([visuals(h),read('beef-profile/'+h+'.json')])
  const canvas=document.createElement('canvas');canvas.hidden=true;canvas.style.display='none';stage.append(canvas)
  const rig=createRig({stage,wire,flexWire:true,bag:true,mask:{checked:false}},canvas)
  if(stock){
   const count=Math.max(...links.map(v=>v.index))+1
   rig.geometry({id:sku,surface:replayMesh(sku,mesh)},hulls,count+2,null,links)
   rig.orbit.target.set(.115,0,sku==='p046'?.19:.24);rig.camera.position.set(.35,-.85,.46);rig.orbit.update()
  }else rig.geometry({id:'p062',surface:flexSurface(mesh),tool:tools[h]},hulls,tools[h].links+2,null,links)
  rig.orbit.addEventListener('change',rig.render)
  return {rig,canvas}
 }
 let current,frames,timer,version=0
 function scrub(){
  if(!frames)return
  const i=+$('time').value,f=frames[i]
  current.rig.pose(f);current.rig.render()
  $('clock').textContent=(i*.05).toFixed(2)+' s'
  if(stock){$('force').textContent=f[3].toFixed(1)+' N normal · '+f[2].length+' contacts';return}
  const [a,b]=edges[site].map(fn=>fn(f[1]))
  $('force').textContent=f[3].toFixed(1)+' N normal · '+(a.distanceTo(b)*1000).toFixed(1)+' mm span'
 }
 function stop(){clearInterval(timer);timer=null;$('play').textContent='Play'}
 $('play').onclick=()=>{
  if(timer)return stop()
  if(+$('time').value===last)$('time').value=0
  $('play').textContent='Pause'
  timer=setInterval(()=>{$('time').stepUp();scrub();if(+$('time').value===last)stop()},50)
 }
 $('time').oninput=()=>{stop();scrub()}
 wire.onchange=()=>{current?.rig.wire();current?.rig.render()}
 sites.forEach((s,i)=>$('site').add(new Option(s.name,i)))
 $('site').onchange=()=>{site=+$('site').value;update()}
 $('legend').innerHTML=Object.keys(colors).map(k=>'<span><i style="background:'+colors[k]+'"></i>'+labels[k]+'</span>').join('')
 $('total').textContent='MuJoCo '+engine+' · '+cases.length+' trials × 2 timesteps · '+cases.filter(placed).length+' placed · '+cases.filter(c=>c.flag).length+' review'
 function update(){
  const id=++version
  stop();frames=null;$('play').disabled=true;$('time').disabled=true
  if(current)current.canvas.style.display='none'
  $('force').textContent='Loading…'
  const url=new URL(location.href)
  for(const [key,v] of Object.entries({hand,site,mu,offset,sku,...(stock?{}:{physics:model})}))url.searchParams.set(key,v)
  history.replaceState(null,'',url)
  if(window!==parent)parent.postMessage({type:'map-selection',url:url.href},location.origin)
  const all=cases.filter(c=>c.hand===hand),rows=all.filter(c=>c.site===site)
  const trial=rows.find(c=>c.mu===mu&&c.offset===offset)
  if(stock){
   $('change').textContent=names[hand]+' · '+all.filter(x=>x.decision==='blocked').length+' blocked · '+all.filter(x=>x.decision==='overlap').length+' overlap · '+all.filter(x=>x.flag==='Joint speed above limit').length+' overspeed · '+all.filter(x=>x.flag==='Timestep disagreement').length+' timestep disagreements'
  }else{
  const comparison=[original,rounded].map(data=>data.cases.filter(c=>c.hand===hand))
  const metric=fn=>comparison.map(rows=>rows.filter(fn).length).join(' → ')
  const outcomes=comparison.map(rows=>rows.find(c=>c.id===trial.id)).map(c=>c.flag||c.decision)
  $('change').textContent=names[hand]+' · Original → rounded · Lifted '+metric(lifted)+' · Placed '+metric(placed)+' · Review '+metric(c=>c.flag)+' / 90 · Selected trial · '+outcomes.join(' → ')
  }
  paint(sites.map((_,i)=>grade(all.filter(c=>c.site===i))),site)
  $('site').value=site
  $('best').textContent='Top tested target · '+sites[best(hand).site].name
  const s=sites[site]
  $('location').textContent=(s.side?'Side':'Top')+' approach · x '+s.x+' mm · z '+s.z+' mm'
  $('counts').replaceChildren()
  for(const [key,label] of Object.entries(names)){
   const b=document.createElement('button')
   b.innerHTML=label+'<b>'+cases.filter(c=>c.hand===key&&c.site===site&&placed(c)).length+' / 9</b>'
   b.setAttribute('aria-pressed',key===hand);b.onclick=()=>{hand=key;update()}
   $('counts').append(b)
  }
  const matrix=$('matrix')
  matrix.innerHTML='<span>μ</span><span>−10</span><span>0</span><span>+10</span>'
  rows.forEach(c=>{
   if(c.offset===-10){const t=document.createElement('span');t.textContent=c.mu;matrix.append(t)}
   const b=document.createElement('button'),k=grade([c])
   b.className=k+(c===trial?' chosen':'');b.textContent=labels[k]
   b.title=c.flag||c.status;b.setAttribute('aria-label',c.mu+' friction, '+c.offset+' mm, '+labels[k])
   b.onclick=()=>{mu=c.mu;offset=c.offset;update()};matrix.append(b)
  })
  $('summary').innerHTML='<b>Here · '+rows.filter(lifted).length+' lifted · '+rows.filter(c=>c.flag).length+' review / 9</b><br>'+names[hand]+' across all targets · '+all.filter(lifted).length+' lifted · '+all.filter(placed).length+' placed · '+all.filter(c=>c.flag).length+' review / 90'
  $('trial').textContent=names[hand]+' · '+s.name
  const reason={blocked:'Approach obstructed',unsettled:'Placement criteria missed',miss:'Insufficient clearance',slip:'Lost hold',overlap:'Overlap ≥ 2 mm',placed:'Stable placement'}
  $('metrics').innerHTML='<b>'+(trial.flag||reason[trial.status])+'</b> · Peak '+trial.force+' N<br>Lift '+trial.lift+' mm · Hold '+trial.held+'/160 · Error '+trial.error+' mm'
  Promise.all([rigs[hand]??=build(hand),read(dir+trial.id+'.json')]).then(([view,data])=>{
   if(id!==version)return
   current=view;frames=data;current.canvas.hidden=false;current.canvas.style.display='block'
   current.rig.wire();scrub();$('play').disabled=false;$('time').disabled=false
  }).catch(report)
 }
 update()
}
init().catch(report)
