(()=>{
 const $=id=>document.getElementById(id)
 const scene=$('scene'),mode=$('mode'),open=$('openPlayer'),grasp=$('grasp')
 const modes={
  retail:{canonical:'Directional feasibility',editor:'Grasp editor',affordance:'SKU grasp heatmap',execution:'Robot execution',reference:'Human reference',generalize:'Generalization',replay:'Fitted replay',jaws:'Parallel jaws',feasibility:'Feasibility map',catalog:'SKU catalog',bottle:'Bottle transfer',upload:'Import RGB video'},
  kitchen:{simulation:'G1 simulator',catalog:'Object catalog'}
 }
 const pages={canonical:'feasibility/directions.html',editor:'feasibility/editor.html',affordance:'feasibility/affordance.html',catalog:'feasibility/catalog.html',feasibility:'feasibility/index.html',simulation:'player.html',upload:'retail/import.html',replay:'retail/player.html',jaws:'retail/grasp.html'}
 const memory={retail:{},kitchen:{}}
 let hand,active,frame=$('simulator')
 function store(q){
  const state=memory[scene.value]
  if(q.has('hand'))hand=q.get('hand')
  if(q.has('sku'))state.sku=q.get('sku')
  if(mode.value==='simulation')state.kitchen=new URLSearchParams(q)
  if(mode.value==='feasibility')state.strategy=q.get('strategy')
  if(mode.value==='generalize')state.seed=q.get('seed')
 }
 function change(s,m,options={}){
  const state=memory[s]
  const q=m==='simulation'?new URLSearchParams(state.kitchen):new URLSearchParams()
  q.set('scene',s);q.set('mode',m)
  if(m==='affordance')q.set('sku',['p010','p046'].includes(state.sku)?state.sku:'p062')
  if(['canonical','editor','simulation','catalog','feasibility','affordance'].includes(m)&&hand)q.set('hand',hand)
  if(['canonical','editor','catalog','feasibility'].includes(m)&&state.sku)q.set('sku',state.sku)
  if(m==='feasibility'&&state.strategy)q.set('strategy',state.strategy)
  if(m==='generalize')q.set('seed',state.seed||42)
  for(const [k,v] of Object.entries(options))q.set(k,v)
  if(['editor','canonical'].includes(m)&&q.get('sku')==='p062')q.set('sku','beef-profile')
  history.pushState(null,'','?'+q);show()
 }
 const tabs=document.querySelector('#robotLab .tabs'),lab=$('robotLab')
 function slide(){
  const b=tabs.querySelector('[aria-pressed=true]')
  if(!b)return
  tabs.style.setProperty('--x',b.offsetLeft+'px')
  tabs.style.setProperty('--w',b.offsetWidth+'px')
 }
 new ResizeObserver(slide).observe(tabs)
 $('expand').onclick=()=>{
  const on=lab.classList.toggle('expanded')
  $('expand').textContent=on?'Restore':'Expand'
  $('expand').setAttribute('aria-pressed',on)
 }
 function escape(e){if(!e.target.closest?.('dialog')&&e.key==='Escape'&&lab.classList.contains('expanded'))$('expand').click()}
 addEventListener('keydown',escape)
 function show(){
  const q=new URLSearchParams(location.search),old=q.get('scene')
  const s=old==='kitchen'||(old==='catalog'&&q.get('sku')?.startsWith('hot3d-'))?'kitchen':'retail'
  const fallback=s==='kitchen'?'simulation':q.has('t')||q.has('view')?'replay':old==='retail'?'execution':'feasibility'
  const requested=['feasibility','catalog','upload','bottle'].includes(old)?old:q.get('mode')
  const m=requested==='feasibility'&&['p010','p046'].includes(q.get('sku'))?'affordance':Object.hasOwn(modes[s],requested)?requested:fallback
  if(m==='feasibility'&&!q.has('sku'))q.set('sku',q.has('hand')||q.has('strategy')?'beef-profile':'p123')
  const bag=m==='feasibility'&&['p123','p062'].includes(q.get('sku'))
  scene.value=s;mode.replaceChildren(...Object.entries(modes[s]).map(([k,v])=>new Option(v,k)));mode.value=m
  const core=s==='retail'?['feasibility','canonical','affordance','editor','catalog','execution']:['simulation','catalog']
  const extra=!core.includes(m)
  tabs.replaceChildren(...core.map(k=>{
   const b=document.createElement('button')
   b.textContent=k==='canonical'?'Directions':k==='editor'?'Grasps':k==='affordance'?'Heatmap':k==='catalog'?modes[s][k]:k==='feasibility'?'Trials':'Simulator'
   b.setAttribute('aria-pressed',k===m||extra&&k==='execution')
   b.onclick=()=>change(s,k)
   return b
  }))
  if(!extra){const label=new Option('All modes','',true,true);label.disabled=true;label.hidden=true;mode.prepend(label);mode.value=''}
  mode.hidden=s==='kitchen'
  active=m
  store(q)
  const stationary=m==='canonical'&&q.get('sku')==='p123'&&(q.get('phase')==='stationary'||!['phase','direction','twist','material'].some(k=>q.has(k)))
  const player=new URL('./sim/'+(stationary?'feasibility/stationary.html':bag?'feasibility/bags.html':pages[m]||'retail/dex.html'),location.href)
  q.delete('scene');q.delete('mode')
  if(['reference','generalize','bottle'].includes(m))q.set('mode',m)
  if(m==='catalog')q.set('collection',s)
  q.set('v','48')
  player.search=q
  // A new browsing context keeps one Back entry per dashboard change.
  const next=frame.cloneNode(false)
  open.href=next.src=player.href
  next.addEventListener('load',()=>{
   const doc=next.contentDocument
   if(!doc)return
   doc.addEventListener('keydown',escape)
   const css=doc.createElement('link')
   css.rel='stylesheet';css.href=new URL('player.css?v=29',location.href).href
   doc.documentElement.dataset.workspace=m
   doc.head.append(css)
  })
  frame.replaceWith(next);frame=next
  grasp.disabled=true;$('notes').open=false
  requestAnimationFrame(slide)
  document.querySelectorAll('[data-scene]').forEach(el=>el.hidden=el.dataset.scene!==(bag||m==='affordance'?'bags':{canonical:'canonical',editor:'editor',simulation:'kitchen',catalog:'catalog',feasibility:'feasibility',bottle:'bottle',upload:'upload'}[m]||'retail'))
 }
 scene.onchange=()=>change(scene.value,scene.value==='kitchen'?'simulation':'feasibility')
 mode.onchange=()=>change(scene.value,mode.value)
 grasp.onchange=()=>{
  const inner=frame.contentDocument?.getElementById('physics')
  if(inner){inner.value=grasp.value;inner.dispatchEvent(new Event('change'))}
 }
 addEventListener('popstate',show)
 addEventListener('message',e=>{
  if(e.origin!==location.origin||e.source!==frame.contentWindow)return
  if(e.data?.type!==({canonical:'canonical-selection',editor:'grasp-selection',affordance:'map-selection',catalog:'catalog-selection',feasibility:'map-selection',simulation:'hot3d-player'})[active]||!e.data?.url)return
  const url=new URL(e.data.url,location.href)
  if(url.origin!==location.origin||url.pathname!==new URL(frame.src).pathname)return
  open.href=url.href
  const q=url.searchParams
  if(active==='simulation'){
   grasp.value=({on:'assist',reference:'reference'})[q.get('assist')]||'raw';grasp.disabled=false
  }
  q.delete('v');q.delete('collection');q.set('scene',scene.value);q.set('mode',active)
  store(q);history.replaceState(null,'','?'+q)
 })
 // Keep navigation inside the same dashboard, including links in the original players.
 function route(e){
  const a=e.target.closest('a[href]')
  if(!a||a.target==='_blank'||a.hasAttribute('download')||e.defaultPrevented||e.button||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return
  const u=new URL(a.href),root=new URL('.',location.href)
  if(u.origin!==root.origin||!u.pathname.startsWith(root.pathname))return
  const path=u.pathname.slice(root.pathname.length),q=u.searchParams
  let s='retail',m
  if(path==='sim/'){s='kitchen';m='simulation'}
  else if(path==='sim/retail/'||path==='sim/retail/dex.html')m=q.get('mode')||'execution'
  else if(path==='sim/retail/grasp.html')m='jaws'
  else if(!path&&q.has('scene')){
   const dest=q.get('scene')
   if(dest==='kitchen'){s='kitchen';m='simulation'}
   else m=dest==='retail'?'execution':dest
  }else return
  if(!Object.hasOwn(modes[s],m))return
  e.preventDefault();q.delete('scene');q.delete('mode');change(s,m,Object.fromEntries(q))
 }
 window.attachLabNavigation=doc=>{
  if(doc.defaultView===frame.contentWindow)doc.addEventListener('click',route)
 }
 $('notes').addEventListener('click',route)
 show()
})()
