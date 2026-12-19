import {createRig,read,visuals,loadSKU} from './rig.js'

const hands={dex1:'Dex1',dex3:'Dex3',brainco:'BrainCo'}
const labels={stack:'Stack',slip:'Slip',miss:'Miss',collision:'Collision',unsettled:'Off target'}
const orderKey='hand-order-v1'
export function comparison(current){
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
  const rig=createRig({stage:q('.viewport'),wire,mask:{checked:false},compact:true},q('canvas'))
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
  get('output').textContent=(i*.04).toFixed(2)+' s'
  get('.step').textContent=['Approach','Close','Lift','Transfer','Lower','Release','Withdraw','Settle'][[.45,.8,1.2,1.9,2.25,2.55,2.9,4].findIndex(t=>i*.04<t)]
  for(const c of cards){
   const frame=c.frames[i]
   c.rig.pose(frame)
   c.load.textContent=frame[2].toFixed(1)+' N'
   if(!c.el.hidden)c.rig.render()
  }
 }
 function describe(card,all,flags,trial){
  const q=card.q
  const result=c=>flags[c.id].conflict||c.status==='stack'&&flags[c.id].speed?'Review':labels[c.status]
  q('.score').textContent=all.filter(c=>result(c)==='Stack').length+' / '+all.length+' stacks'
  q('.measure').textContent=result(trial)+' · Lift '+trial.lift+' mm · Error '+trial.error+' mm'
  const grid=q('.cells');grid.replaceChildren()
  const axis=text=>grid.append(Object.assign(document.createElement('span'),{textContent:text}))
  axis('g / μ')
  const row=all.filter(c=>c.offset===state.offset)
  for(const mu of new Set(row.map(c=>c.mu)))axis(mu)
  for(const [i,c] of row.entries()){
   if(i%3===0)axis(c.mass)
   const b=document.createElement('button')
   b.className=result(c)==='Review'?'review':c.status
   b.textContent=result(c)
   b.title=c.mass+' g · μ '+c.mu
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
   const [data,checks,report]=await Promise.all([read(path+'map.json'),read('checks.json'),read('feedback.json')])
   if(ticket!==version)return
   for(const [k,values,unit] of [['mass',data.masses_g,' g'],['mu',data.friction,''],['offset',data.offsets_mm,' mm']]){
    const input=get('.'+k)
    if(!values.includes(state[k]))state[k]=k==='mu'?values.at(-1):values[0]
    input.replaceChildren(...values.map(v=>new Option(v+unit,v,false,v===state[k])))
   }
   const results=await Promise.all(cards.map(async card=>{
    const hand=card.hand,off=rgb&&hand==='brainco'&&!feedback.checked
    const all=data.cases.filter(c=>c.hand===hand).map(c=>off?{...c,...c.control}:c).sort((a,b)=>a.mass-b.mass||a.mu-b.mu)
    const flags=off?report[data.id].flags:checks[data.id][rgb?'rgb':mode==='fixed'?'fixed':'exact']
    const trial=all.find(c=>c.mass===state.mass&&c.offset===state.offset&&c.mu===state.mu)
    const [frames,hulls,links]=await Promise.all([read(path+(off?'off-':'')+trial.id+'.json'),read(prefix+hand+'.json'),visuals(hand)])
    return {card,all,flags,trial,frames,hulls,links}
   }))
   const [mask]=await Promise.all([data.geometry==='tray'?read(prefix+'mask.json'):null,loadSKU(data)])
   if(ticket!==version)return
   for(const {card,all,flags,trial,frames,hulls,links} of results){
    if(card.sku!==data.id){
     card.rig.geometry(data,hulls,frames[0][0].length,mask,links)
     card.sku=data.id
    }
    card.frames=frames
    describe(card,all,flags,trial)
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
  get('.item').textContent=state.name
  plan.value=state.sku==='cat-can'?'fixed':state.strategy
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
 modal.oncancel=e=>{if(focus){e.preventDefault();expand(focus)}}
 scrub.oninput=()=>{stop();draw(+scrub.value)}
 start.onclick=()=>{
  if(raf)return stop()
  const begin=performance.now()-(+scrub.value===87?0:+scrub.value*40)
  function tick(t){
   const i=Math.max(0,Math.min(87,Math.floor((t-begin)/40)))
   if(i!==+scrub.value)draw(i)
   if(i===87)stop();else raf=requestAnimationFrame(tick)
  }
  raf=requestAnimationFrame(tick);start.textContent='Pause'
 }
}
