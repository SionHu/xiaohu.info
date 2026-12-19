(()=>{
 const scene=document.querySelector('#scene'),frame=document.querySelector('#simulator'),open=document.querySelector('#openPlayer')
 const grasp=document.querySelector('#grasp')
 const modeFor=q=>({on:'assist',reference:'reference'})[q.get('assist')]||'raw'
 grasp.onchange=()=>{
  const inner=frame.contentDocument?.querySelector('#physics')
  if(!inner)return
  inner.value=grasp.value
  inner.dispatchEvent(new Event('change'))
 }
 function show(){
  const q=new URLSearchParams(location.search)
  scene.value=['catalog','kitchen','feasibility','upload','bottle'].includes(q.get('scene'))?q.get('scene'):'retail'
  grasp.disabled=true;grasp.value=modeFor(q)
  if(scene.value==='bottle')q.set('mode','bottle')
  const mode=q.get('mode')
  let path=scene.value==='catalog'?'feasibility/catalog.html':scene.value==='feasibility'?'feasibility/index.html':scene.value==='kitchen'?'player.html':scene.value==='upload'?'retail/import.html':
   mode==='replay'||q.has('t')||q.has('view')?'retail/player.html':mode==='jaws'?'retail/grasp.html':'retail/dex.html'
  const player=new URL('./sim/'+path,location.href)
  q.delete('scene');q.set('v',scene.value==='kitchen'?'13':scene.value==='feasibility'?'15':scene.value==='catalog'?'11':'7');player.search=q
  open.href=frame.src=player.href
  document.querySelector('#notes').open=false
  document.querySelectorAll('[data-scene]').forEach(el=>el.hidden=el.dataset.scene!==scene.value)
 }
 scene.onchange=()=>{history.pushState(null,'','?scene='+scene.value);show()}
 addEventListener('popstate',show)
 addEventListener('message',e=>{
  if(e.origin!==location.origin||e.source!==frame.contentWindow||scene.value!=='catalog'||e.data?.type!=='catalog-selection')return
  const u=new URL(frame.src);u.searchParams.set('sku',e.data.id);open.href=u.href
  history.replaceState(null,'','?scene=catalog&sku='+encodeURIComponent(e.data.id))
 })
 addEventListener('message',e=>{
  if(e.origin!==location.origin||e.source!==frame.contentWindow||scene.value!=='kitchen'||e.data?.type!=='hot3d-player')return
  const u=new URL(e.data.url,location.href)
  if(u.origin!==location.origin||u.pathname!==new URL('./sim/player.html',location.href).pathname)return
  grasp.value=modeFor(u.searchParams);grasp.disabled=false
  open.href=u.href;u.searchParams.set('scene','kitchen');history.replaceState(null,'',location.pathname+u.search)
 })
 show()
})()
