(()=>{
 const scene=document.querySelector('#scene'),frame=document.querySelector('#simulator'),open=document.querySelector('#openPlayer')
 function show(){
  const q=new URLSearchParams(location.search)
  scene.value=['kitchen','upload','bottle'].includes(q.get('scene'))?q.get('scene'):'retail'
  if(scene.value==='bottle')q.set('mode','bottle')
  const mode=q.get('mode')
  let path=scene.value==='kitchen'?'player.html':scene.value==='upload'?'retail/import.html':
   mode==='replay'||q.has('t')||q.has('view')?'retail/player.html':mode==='jaws'?'retail/grasp.html':'retail/dex.html'
  const player=new URL('./sim/'+path,location.href)
  q.delete('scene');q.set('v',scene.value==='kitchen'?'12':'7');player.search=q
  open.href=frame.src=player.href
  document.querySelector('#notes').open=false
  document.querySelectorAll('[data-scene]').forEach(el=>el.hidden=el.dataset.scene!==scene.value)
 }
 scene.onchange=()=>{history.pushState(null,'','?scene='+scene.value);show()}
 addEventListener('popstate',show)
 addEventListener('message',e=>{
  if(e.origin!==location.origin||e.source!==frame.contentWindow||scene.value!=='kitchen'||e.data?.type!=='hot3d-player')return
  const u=new URL(e.data.url,location.href)
  if(u.origin!==location.origin||u.pathname!==new URL('./sim/player.html',location.href).pathname)return
  open.href=u.href;u.searchParams.set('scene','kitchen');history.replaceState(null,'',location.pathname+u.search)
 })
 show()
})()
