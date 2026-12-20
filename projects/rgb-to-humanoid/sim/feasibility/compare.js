import {inventory} from './inventory.js?v=34'
import {bags} from './bags.js?v=34'
import {createRig,read,visuals,loadSKU} from './rig.js?v=34'

const hands={dex1:'Dex1',dex3:'Dex3',brainco:'BrainCo'}
const labels={stack:'Stack',slip:'Slip',miss:'Miss',collision:'Collision',unsettled:'Off target'}
const orderKey='hand-order-v1'
export function comparison(current,bagID){
 const bag=bags[bagID],dt=bag?50:40,last=bag?74:87
 const launch=document.querySelector('#compareHands')
 const modal=document.createElement('dialog')
 modal.className='bench'
 modal.setAttribute('aria-label','Compare hands')
 modal.innerHTML=`
 <div class="benchTop"><b>Hand comparison</b><span class="item"></span>
 <button class="order">Reset layout</button><button class="exit">Done</button></div>
 <div class="settings">
 <label>Strategy<select class="plan"><option value="vision">RGB localization</option><option value="adaptive">Exact XY</option><option value="fixed">Fixed</option></select></label>
 <label>Mass<select class="mass"></select></label><label>Friction μ<select class="mu"></select></label><label>Offset<select class="offset"></select></label>
 <label><input class="feedback" type="checkbox"> BrainCo correction</label>
 <label><input class="wire" type="checkbox"> Hulls</label>
 <button class="home">Reset view</button></div>
 <div class="panes"></div><div class="notice" role="status"></div>
 <div class="transport"><button class="start">Play</button><input class="scrub" type="range" aria-label="Synchronized frame" min="0" max="87"><output></output><span class="step"></span></div>
 <div class="legend">Recorded MuJoCo trials · Scores exclude overspeed stacks and timestep disagreements. Drag a grip or use its arrow keys to reorder.</div>`
 document.body.append(modal)
 const get=s=>modal.querySelector(s),panes=get('.panes'),scrub=get('.scrub'),start=get('.start'),plan=get('.plan')
 const cards=[],wire=get('.wire'),feedback=get('.feedback')
 if(bag){
  get('.benchTop').innerHTML=`<select aria-label="SKU" class="package"></select><span class="item"></span><a target="_blank" rel="noopener" href="${bag.video}">Video ${bag.time} ↗</a><a href="${bag.product}" target="_blank" rel="noopener">Product ↗</a><a href="${bagID}/revised/comparison.csv" download>Paired CSV ↓</a><button class="order">Reset layout</button><button hidden class="exit"></button>`
  for(const item of inventory)get('.package').add(new Option(item.name+(item.tested?'':' · Catalog only'),item.id))
  get('.package').value=bagID
  get('.package').onchange=e=>{window.top.location.href=new URL('../../?scene='+(!inventory.find(x=>x.id===e.target.value).tested?'catalog':'feasibility')+'&sku='+e.target.value,location.href)}
  plan.replaceChildren(new Option('Original','fixed'),new Option(bagID==='p123'?'Dual support':'Wide pads','revised'))
  if(bagID==='p062'){
   plan.replaceChildren(new Option('Original hands','fixed'))
   const csv=get('.benchTop a[download]')
   csv.href='p062/results.csv';csv.textContent='Trials CSV ↓'
  }
  plan.setAttribute('aria-label','Grasp strategy')
  get('.mass').parentElement.firstChild.textContent='Grasp height'
  scrub.max=last
  get('.legend').innerHTML=`MuJoCo 4.1 · Original → ${bagID==='p123'?'dual support':'wide pads'} · 27 trials per hand. Rows show height in mm and columns show friction μ. Green marks the goal.
  <details><summary>What changed?</summary>${bagID==='p123'?'Two independent Cartesian wrists pinch opposite parts of the bag top. The second hand mirrors the first in geometry, inertia, joint limits and collision shapes. This tests bilateral support, without elbows, shoulders or a balance controller.':'Teal pads attach to the finger links. Each pad adds mass, a passive spring (1,800 N/m), damping (6 N·s/m) and 4 mm of nominal travel. These are proposed attachments, not stock fingertips. We count each pad and its parent as a single link.'} Both strategies also retune finger closure and use two overlapping ramps for horizontal motion. The pad strategy releases 10 mm higher. These are combined hardware and control tests. The original and revised runs use identical bag properties and scoring. Switch strategy to replay the same instant. <a href="${bagID}/revised/results.csv" download>Revised trials</a> · <a href="${bagID}/results.csv" download>Original trials</a></details>
  <details><summary>Model assumptions and pass criteria</summary>${bag.note} The 90-node elastic volume approximates the filled package. It does not simulate individual contents, trapped air, tears or crushing. ${bagID==='p062'?'Two photographic faces on an estimated skin. Contact uses the underlying elastic volume.':'Front and rear from the 5 lb Chewy listing. Folds and depth are estimates.'} Assumed effective stiffness ${bag.young} kPa, Poisson ratio 0.30. No material measurements. The rig attempts a 105 mm lift and 240 mm transfer. A pass requires at least two loaded links with over 20 mm clearance for 145 of 160 transfer samples, less than 2 mm penetration, under 25 mm final horizontal error and a settled bag over 240 mm tall. Placement must agree at 1 and 0.5 ms with no driven finger overspeed. Lifted means ≥ 20 mm clearance at both timesteps with no flag. Signed tetrahedral volumes checked at recorded frames. Review excludes speed violations, timestep disagreement or inverted mesh elements. Force is summed normal contact, not upward support. <a href="${bagID}/support.csv" download>Original vertical force</a> · <a href="${bagID}/revised/support.csv" download>Revised vertical force</a> for 255 mm, μ 0.65, zero offset. No attachment, pose correction or lift assistance. Results describe this grasp only.</details>`
 }
 if(bagID==='p062'){
  get('.legend').textContent='Original hands only · 27 trials per hand. Rows show grasp height and columns show friction. Padded tests have been retired, including the directional and editor reports. '+bag.note+' Estimated 90-node filled volume, 4.5 kPa stiffness. Grip and damage limits are unmeasured.'
 }
 let order=Object.keys(hands),state,version=0,raf=0,focus,drag,linking=false
 try{
  const saved=JSON.parse(localStorage.getItem(orderKey))
  if(Array.isArray(saved)&&saved.slice().sort().join()==order.slice().sort().join())order=saved
 }catch{}
 function arrange(){
  for(const card of cards)card.el.style.order=order.indexOf(card.hand)
  try{localStorage.setItem(orderKey,JSON.stringify(order))}catch{}
 }
 function move(hand,index){
  if(index<0||index>=cards.length||focus)return
  const prev=cards.map(c=>c.el.getBoundingClientRect())
  order.splice(order.indexOf(hand),1);order.splice(index,0,hand);arrange()
  cards.find(c=>c.hand===hand).el.scrollIntoView({block:'nearest',inline:'nearest'})
  if(!matchMedia('(prefers-reduced-motion: reduce)').matches)cards.forEach(({el},i)=>{
   const rect=el.getBoundingClientRect()
   el.animate([{transform:'translate('+(prev[i].left-rect.left)+'px,'+(prev[i].top-rect.top)+'px)'},{transform:'none'}],{duration:190,easing:'ease-out'})
  })
 }
 function expand(card){
  focus=focus===card?null:card
  for(const c of cards){
   c.el.hidden=!!focus&&c!==focus
   c.zoom.textContent=c===focus?'Restore':'Expand'
   c.zoom.setAttribute('aria-expanded',c===focus)
   c.grip.disabled=!!focus
  }
  panes.classList.toggle('solo',!!focus)
 }
 function make(hand){
  const el=document.createElement('div')
  el.className='pane'
  el.dataset.hand=hand
  el.innerHTML=`<div class="paneTop"><button class="grip" aria-label="Move ${hands[hand]} with arrow keys" title="Drag or use arrow keys">⠿</button><b>${hands[hand]}</b><span class="score"></span><button class="zoom">Expand</button></div>
  <div class="viewport"><canvas aria-label="${hands[hand]} grasp"></canvas><span class="load"></span></div>
  <div class="measure"></div><div class="cells"></div>`
  panes.append(el)
  const q=s=>el.querySelector(s),grip=q('.grip'),zoom=q('.zoom')
  const rig=createRig({stage:q('.viewport'),wire,mask:{checked:false},compact:true,bag:!!bag},q('canvas'))
  const card={el,hand,grip,zoom,rig,q,load:q('.load')}
  cards.push(card)
  rig.orbit.addEventListener('change',()=>{
   if(linking)return
   linking=true
   for(const c of cards){
    if(c!==card){
     c.rig.camera.position.copy(rig.camera.position)
     c.rig.orbit.target.copy(rig.orbit.target)
     c.rig.orbit.update()
    }
    c.rig.render()
   }
   linking=false
  })
  zoom.onclick=()=>expand(card)
  grip.onkeydown=e=>{
   if(!e.key.startsWith('Arrow'))return
   e.preventDefault();move(hand,order.indexOf(hand)+(['ArrowLeft','ArrowUp'].includes(e.key)?-1:1))
  }
  grip.onpointerdown=e=>{
   if(e.button||drag)return
   grip.setPointerCapture(e.pointerId)
   drag={x:e.clientX,y:e.clientY,id:e.pointerId}
   el.classList.add('moving')
  }
  grip.onpointermove=e=>{
   if(drag?.id===e.pointerId&&panes.scrollWidth>panes.clientWidth){
    const box=panes.getBoundingClientRect()
    if(e.clientX>box.right-32||e.clientX<box.left+32)panes.scrollLeft+=e.clientX>box.right-32?18:-18
   }
   if(drag?.id===e.pointerId)el.style.transform='translate('+(e.clientX-drag.x)+'px,'+(e.clientY-drag.y)+'px)'
  }
  grip.onlostpointercapture=e=>{
   if(drag?.id!==e.pointerId)return
   el.classList.remove('moving');el.style.transform='';drag=null
  }
  grip.onpointerup=e=>{
   if(drag?.id!==e.pointerId)return
   el.style.transform=''
   const target=cards.find(c=>{
    const r=c.el.getBoundingClientRect()
    return e.clientX>=r.left&&e.clientX<=r.right&&e.clientY>=r.top&&e.clientY<=r.bottom
   })
   if(target)move(hand,order.indexOf(target.hand))
  }
 }
 function stop(){cancelAnimationFrame(raf);raf=0;start.textContent='Play'}
 function draw(i){
  scrub.value=i
  get('output').textContent=(i*dt/1000).toFixed(2)+' s'
  get('.step').textContent=bag?['Approach','Close','Lift','Transfer','Lower','Release','Withdraw','Settle'][[9,17,26,42,51,59,67,75].findIndex(k=>i<k)]:['Approach','Close','Lift','Transfer','Lower','Release','Withdraw','Settle'][[.45,.8,1.2,1.9,2.25,2.55,2.9,4].findIndex(t=>i*.04<t)]
  for(const c of cards){
   const frame=c.frames[i]
   c.rig.pose(frame)
   c.load.textContent=frame[bag?3:2].toFixed(1)+' N normal'
   if(!c.el.hidden)c.rig.render()
  }
 }
 function describe(card,all,flags,trial,pair){
  const q=card.q
  const result=c=>bag?({placed:'Placed',review:'Review',miss:'No lift',slip:'Lost hold',overlap:'Overlap',unsettled:'Unsettled'})[c.decision]:flags[c.id].conflict||c.status==='stack'&&flags[c.id].speed?'Review':labels[c.status]
  q('.score').textContent=all.filter(c=>result(c)===(bag?'Placed':'Stack')).length+' / '+all.length+(bag?' placed':' stacks')
  q('.measure').textContent=result(trial)+' · Lift '+trial.lift+' mm · Error '+trial.error+' mm'
  if(bag){
   const metric=predicate=>pair.map(group=>group.filter(c=>c.hand===card.hand&&predicate(c)).length).join(' → ')
   q('.score').textContent='Lifts '+metric(c=>c.lifted)+'  ·  Placed '+metric(c=>c.decision==='placed')
   const [orig,next]=pair.map(group=>group[trial.id])
   const compare=document.createElement('div')
   compare.className='paired'
   compare.textContent=bagID==='p062'?'Lift '+orig.lift+' mm · Hold '+orig.held+' / 160':'Lift '+orig.lift+' → '+next.lift+' mm    ·    Hold '+orig.held+' → '+next.held+' / 160'
   q('.measure').textContent=result(trial)+' · Error '+trial.error+' mm'
   compare.title=bagID==='p062'?'Loaded hold samples':'Original → revised. Hold counts 5 ms samples with 2+ loaded links and >20 mm clearance.'
   q('.measure').prepend(compare)
   const reason=trial.flag||(trial.rate>1||trial.repeatRate>1?'Joint speed above limit':trial.decision==='review'?'Placement varies with timestep':trial.status==='miss'?(trial.force?'Insufficient clearance':'No loaded contact'):trial.status==='slip'?trial.held+' of 145 required hold samples':trial.status==='unsettled'?trial.error>25?'Outside target':trial.settleSpeed>=.1?'Still moving':'Placement or stability failed':trial.status==='overlap'?'Excessive penetration':'Stable at both timesteps')
   q('.measure').append(document.createElement('br'),document.createTextNode(reason+' · '+trial.force+' N peak normal'))
  }
  const grid=q('.cells');grid.replaceChildren()
  const axis=text=>grid.append(Object.assign(document.createElement('span'),{textContent:text}))
  axis(bag?'mm / μ':'g / μ')
  const row=all.filter(c=>c.offset===state.offset)
  for(const mu of new Set(row.map(c=>c.mu)))axis(mu)
  for(const [i,c] of row.entries()){
   if(i%3===0)axis(c.mass)
   const b=document.createElement('button')
   b.className=result(c)==='Review'?'review':c.status
   b.textContent=result(c)
   b.title=c.mass+(bag?' mm · μ ':' g · μ ')+c.mu
   b.setAttribute('aria-label',b.title+' · '+result(c))
   b.setAttribute('aria-pressed',c.id===trial.id)
   b.onclick=()=>{state.mass=c.mass;state.mu=c.mu;refresh()}
   grid.append(b)
  }
 }
 async function refresh(){
  const ticket=++version
  stop();scrub.disabled=start.disabled=true
  panes.inert=true;panes.classList.add('waiting')
  get('.notice').textContent='Loading matched trials…'
  try{
   const mode=plan.value,rgb=mode==='vision',prefix=state.sku+'/',path=prefix+(rgb?'rgb/':mode==='adaptive'?'adaptive/':'')
   feedback.parentElement.hidden=!rgb
   const revised=bag&&mode==='revised'
   const pair=bagID==='p062'?[await read(prefix+'results.json')]:bag?await Promise.all([read(prefix+'results.json'),read(prefix+'revised/results.json'),read(prefix+'revised/rig.json')]):null
   const [data,checks,report]=bag?[{id:bagID,cases:pair[revised?1:0].map(c=>({...c,mass:c.height})),masses_g:bagID==='p062'?[255,268,280]:[245,255,268],friction:[.15,.35,.65],offsets_mm:[-10,0,10]}]:await Promise.all([read(path+'map.json'),read('checks.json'),read('feedback.json')])
   if(ticket!==version)return
   for(const [k,values,unit] of [['mass',data.masses_g,bag?' mm':' g'],['mu',data.friction,''],['offset',data.offsets_mm,' mm']]){
    const input=get('.'+k)
    if(!values.includes(state[k]))state[k]=k==='mu'?values.at(-1):values[0]
    input.replaceChildren(...values.map(v=>new Option(v+unit,v,false,v===state[k])))
   }
   const results=await Promise.all(cards.map(async card=>{
    const hand=card.hand,off=rgb&&hand==='brainco'&&!feedback.checked
    const all=data.cases.filter(c=>c.hand===hand).map(c=>off?{...c,...c.control}:c).sort((a,b)=>a.mass-b.mass||a.mu-b.mu)
    const flags=bag?null:off?report[data.id].flags:checks[data.id][rgb?'rgb':mode==='fixed'?'fixed':'exact']
    const trial=all.find(c=>c.mass===state.mass&&c.offset===state.offset&&c.mu===state.mu)
    const [frames,hulls,links]=await Promise.all([read(path+(revised?'revised/':'')+(off?'off-':'')+trial.id+'.json'),read((bag?'beef-profile/':prefix)+hand+'.json'),visuals(hand)])
    return {card,all,flags,trial,frames,hulls,links}
   }))
   const [mask]=await Promise.all([data.geometry==='tray'?read(prefix+'mask.json'):null,loadSKU(data)])
   if(ticket!==version)return
   for(const {card,all,flags,trial,frames,hulls,links} of results){
    if(card.sku!==data.id){
     const tool=bagID==='p062'?{links:frames[0][0].length,pads:[]}:pair?.[2][card.hand]
     card.rig.geometry({...data,tool},hulls,bag?tool.links+2:frames[0][0].length,mask,links)
     card.sku=data.id
    }
    card.frames=frames
    describe(card,all,flags,trial,pair?.slice(0,2))
   }
   if(bag){
    const url=new URL(location.href)
    for(const [key,value] of Object.entries({sku:bagID,strategy:mode,height:state.mass,mu:state.mu,offset:state.offset}))url.searchParams.set(key,value)
    history.replaceState(null,'',url)
    if(parent!==window)parent.postMessage({type:'map-selection',url:url.href},location.origin)
   }
   draw(+scrub.value)
   panes.inert=false;panes.classList.remove('waiting')
   scrub.disabled=start.disabled=false;get('.notice').textContent=''
  }catch(e){if(ticket===version)get('.notice').textContent='Trial unavailable. '+e.message}
 }
 launch.onclick=()=>{
  state=current()
  if(!state)return
  modal.showModal()
  if(!cards.length)Object.keys(hands).forEach(make)
  arrange()
  get('.item').textContent=bag?bag.mass+' g · '+bag.dimensions:state.name
  plan.value=bagID==='p062'?'fixed':state.sku==='cat-can'?'fixed':state.strategy
  plan.disabled=state.sku==='cat-can'
  feedback.checked=!state.off
  scrub.value=Math.max(0,state.frame)
  panes.scrollLeft=0
  refresh()
 }
 for(const key of ['mass','mu','offset'])get('.'+key).onchange=e=>{state[key]=+e.target.value;refresh()}
 plan.onchange=feedback.onchange=refresh
 wire.onchange=()=>cards.forEach(c=>{c.rig.wire();c.rig.render()})
 get('.home').onclick=()=>cards[0].rig.reset()
 get('.order').onclick=()=>{if(focus)expand(focus);order=Object.keys(hands);arrange()}
 get('.exit').onclick=()=>modal.close()
 modal.onclose=()=>{stop();version++;if(focus)expand(focus)}
 modal.oncancel=e=>{if(bag)e.preventDefault();if(focus){e.preventDefault();expand(focus)}}
 scrub.oninput=()=>{stop();draw(+scrub.value)}
 start.onclick=()=>{
  if(raf)return stop()
  const begin=performance.now()-(+scrub.value===last?0:+scrub.value*dt)
  function tick(t){
   const i=Math.max(0,Math.min(last,Math.floor((t-begin)/dt)))
   if(i!==+scrub.value)draw(i)
   if(i===last)stop();else raf=requestAnimationFrame(tick)
  }
  raf=requestAnimationFrame(tick);start.textContent='Pause'
 }
}
