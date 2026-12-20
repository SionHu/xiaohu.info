import {read,visuals,createRig,loadSKU} from './rig.js?v=41'
const ui=Object.fromEntries([...document.querySelectorAll('[id]')].map(x=>[x.id,x]))
const names={dex1:'Dex1',dex3:'Dex3',brainco:'BrainCo'},bands=['Lower rim','Wall','Upper rim']
const data={id:'beef-profile',geometry:'profile',diameter_mm:66.04,height_mm:36.83,mask:{checked:false,heightFraction:.6}}
const prefix='canonical/atlas/'
const [report,validation]=await Promise.all([read(prefix+'report.json'),read(prefix+'validation.json'),loadSKU(data)])
const rig=createRig({stage:ui.stage,wire:ui.wire,mask:data.mask},document.querySelector('canvas'))
rig.orbit.addEventListener('change',rig.render)
ui.wire.onchange=()=>{rig.wire();rig.render()}
ui.reset.onclick=()=>{rig.reset();rig.render()}
const pct=(v,n)=>n?(100*v/n).toFixed(1)+'%':'—'
const pass=c=>c.pair.every(r=>r.reason==='held')
const peak=c=>Math.max(...c.pair.map(r=>r.peak||0))
const held=arr=>arr.filter(pass).length
function row(parent,...cols){
 const tr=parent.insertRow()
 for(const text of cols)tr.insertCell().append(text)
 return tr
}
function button(label,fn,active){
 const b=document.createElement('button')
 b.type='button';b.textContent=label;b.onclick=fn
 if(active!=null)b.setAttribute('aria-pressed',active)
 return b
}
const angle=v=>Math.round(Math.acos(Math.min(1,Math.max(-1,v[2])))*180/Math.PI)
const format=a=>a.map(v=>v.toFixed(2)).join(', ')
const shade=f=>'hsl(165 45% '+(96-69*f)+'%)'
let h,lib,tests,views,current,timer,version=0
function stop(){clearInterval(timer);timer=null;ui.play.textContent='Play'}
function draw(){
 const a=views[current].frames,i=+ui.seek.value
 rig.pose(a.length===1?a[0]:a[i]);rig.render()
 ui.time.textContent=((i===38?1895:i*50)/1000).toFixed(2)+' s'
}
ui.seek.oninput=()=>{stop();draw()}
ui.play.onclick=()=>{
 if(timer)return stop()
 if(+ui.seek.value>=38||+ui.seek.value===30)ui.seek.value=0
 const origin=performance.now()-50*ui.seek.value
 ui.play.textContent='Pause'
 timer=setInterval(()=>{
  const i=Math.min(38,Math.floor((performance.now()-origin)/50))
  if(+ui.seek.value!==i){ui.seek.value=i;draw()}
  if(i===38)stop()
 },30)
}
function stress(){
 const cap=ui.force.value===''?Infinity:Math.max(0,ui.force.valueAsNumber)
 ui.validation.replaceChildren()
 ui.exceptions.replaceChildren()
 for(const [k,{key,cases}] of Object.entries(validation)){
  const good=cases.filter(pass)
  const median=m=>{
   const a=good.map(c=>Math.max(...c.pair.map(r=>r[m]))).sort((x,y)=>x-y)
   return ((a[Math.floor(a.length/2)]+a[Math.floor((a.length-1)/2)])/2).toFixed(2)
  }
  const b=button(names[k]+' '+(key==='prior'?key:'#'+key),()=>{hand(k,key);ui.stage.scrollIntoView({block:'center'})},k===h&&key===current)
  row(ui.validation,b,good.length+'/60',median('peak'),median('travel'),median('slip'),median('tilt')+'°',good.filter(c=>peak(c)<=cap).length+'/60')
  for(const c of cases.filter(c=>!pass(c))){
   const [g,mu,y,f,x,yaw]=c.condition
   row(ui.exceptions,names[k],String(g),String(mu),x+', '+y,yaw+'°',String(f),c.pair.map(r=>r.reason).join(' / '))
  }
 }
 ui.stress.replaceChildren()
 for(const t of tests){
  const a=t.cases,base=a.slice(0,27)
  const b=button(t.key==='prior'?'Prior':'#'+t.key,()=>{select(t.key);ui.stage.scrollIntoView({block:'center'})},t.key===current)
  row(ui.stress,b,held(base),held(a.slice(27,33)),held(a.slice(33,37)),held(a.slice(37)),Math.max(...base.map(peak)).toFixed(1)+' N',held(base.filter(c=>peak(c)<=cap)))
 }
}
ui.force.oninput=stress
function select(key){
 stop();current=key;ui.pose.value=key
 const t=tests.find(a=>a.key===key)
 const example=lib.poses[key]??{pose:t.pose,pair:t.cases.find(c=>c.condition.join()==='95.25,0.35,0,0').pair}
 const p=example.pose,r=example.pair[0],g=p.grid,v=views[key]
 const single=v.frames.length===1
 ui.play.disabled=ui.seek.disabled=single
 if(single)ui.seek.value=30
 ui.target.textContent=g?bands[g[2]]+' target · '+angle(p.direction)+'° tilt · '+g[1]+'° roll · '+g[3]+' mm depth':'Prior optimized fit'
 ui.command.textContent='XYZ shift (mm) '+format(p.shift.map(n=>n*1000))+' · Closure targets '+format(p.close)+(h==='dex1'?' m':' rad')
 ui.metrics.textContent='1 ms run · '+r.held+'/140 loaded · '+r.peak.toFixed(1)+' N peak · '+r.travel.toFixed(2)+' mm wrist-relative drift · '+r.slip.toFixed(1)+' mm/s mean tangential slip'
 ui.map.replaceChildren()
 const sums=v.areas.map(a=>a.reduce((x,y)=>x+y,0)),max=Math.max(...v.areas.flat())
 for(const i of [2,1,0])v.areas[i].forEach((force,j)=>{
  const cell=document.createElement('span')
  cell.title=bands[i]+' · '+j*30+'° to '+(j+1)*30+'° · '+force.toFixed(3)+' N'
  cell.style.background=shade(force/max);ui.map.append(cell)
 })
 ui.areas.textContent=[2,1,0].map(i=>bands[i]+' '+pct(sums[i],sums.reduce((x,y)=>x+y,0))).join(' · ')
 ui.limits.replaceChildren()
 if(t){
  const block=document.createElement('details')
  const head=document.createElement('summary');head.textContent='All 41 settings for '+(key==='prior'?'prior fit':'pose #'+key)
  block.append(head)
  for(const c of t.cases){
   const [mass,mu,y,push]=c.condition,entry=document.createElement('div')
   entry.textContent=mass+' g · μ '+mu+' · Y '+y+' mm · push '+push+' N → '+c.pair.map(r=>r.reason).join(' / ')+' · '+peak(c).toFixed(2)+' N peak'
   block.append(entry)
  }
  ui.limits.append(block)
 }else ui.limits.textContent='Snapshot only. Choose one of the seven table entries for detailed trials.'
 stress();draw()
 history.replaceState(null,'','?hand='+h+'&pose='+key)
}
ui.pose.onchange=()=>select(ui.pose.value)
async function hand(name,key){
 const rev=++version
 stop();ui.play.disabled=ui.seek.disabled=ui.pose.disabled=ui.force.disabled=true
 ui.stress.replaceChildren()
 ui.hand.value=name
 const load=k=>read(prefix+name+'-'+k+'.json')
 const [a,b,d,links,hulls]=await Promise.all([load('library'),load('trials'),load('views'),visuals(name),read('beef-profile/'+name+'.json')])
 if(rev!==version)return
 h=name;lib=a;tests=b;views=d
 rig.geometry(data,hulls,views.prior.frames[0][0].length,null,links)
 const info=report[h]
 ui.comparison.replaceChildren()
 for(const [id,label] of Object.entries(names)){
  const m=report[id]
  row(ui.comparison,button(label,()=>hand(id),id===h),'60,480',m.clear,m.passes,pct(m.passes,m.clear),m.directions.filter(([n])=>n).length+' /42')
 }
 ui.insight.textContent=names[h]+' · '+pct(info.passes,60480)+' of the entire grid passed. '+(60480-info.clear).toLocaleString()+' candidates would cross the support plane during open approach. Of the rest, '+(info.clear-info.passes).toLocaleString()+' failed physical evaluation.'
 ui.bands.replaceChildren()
 info.bands.forEach(([n,total],i)=>row(ui.bands,bands[i],total,n,pct(n,total)))
 ui.failures.textContent='First failing check at 1 ms or disagreement at 0.5 ms · '+Object.entries(info.fail).map(([k,v])=>k+' '+v).join(' · ')
 ui.directions.replaceChildren()
 const order=report.vectors.map((v,i)=>i).sort((x,y)=>report.vectors[y][2]-report.vectors[x][2])
 for(const i of order){
  const [n,total]=info.directions[i],vec=report.vectors[i]
  const tile=button('',()=>{
   for(const el of ui.directions.children)el.classList.toggle('chosen',el===tile)
   ui.direction.textContent='Direction '+i+' · XYZ ['+format(vec)+'] · '+n+' held / '+total+' clear · '+(1440-total)+' blocked'
  })
  tile.innerHTML='<span>'+angle(vec)+'°</span>'+pct(n,total)
  tile.style.background=total?shade(n/total):'#e3e6e7'
  if(n/total>.6)tile.style.color='white'
  ui.directions.append(tile)
 }
 ui.directions.firstChild.click()
 ui.progress.replaceChildren()
 for(const a of info.progress)row(ui.progress,...a)
 ui.random.textContent='Uniform check · '+info.random+'/200 randomly sampled clear poses passed. Guided search found '+info.progress.at(-1)[1]+'/480. The latter includes off-grid refinements.'
 ui.files.replaceChildren()
 for(const [suffix,label] of Object.entries({holds:'All grid holds',grid:'Candidate grid',census:'Scores',library:'Guided library',trials:'Robustness'})){
  const link=document.createElement('a');link.href=prefix+h+'-'+suffix+'.json';link.download='';link.textContent=label+' ↓';ui.files.append(link)
 }
 ui.pose.replaceChildren()
 const ids=tests.map(t=>t.key)
 for(const k of [...ids,...Object.keys(lib.poses).filter(k=>!ids.includes(k))]){
  const p=lib.poses[k]?.pose
  ui.pose.add(new Option(p?'#'+k+' · '+bands[p.grid[2]]+' · '+p.grid[1]+'°'+(ids.includes(k)?' · Replay':''):'Prior fit · Replay',k))
 }
 ui.pose.disabled=ui.force.disabled=false
 select(Object.hasOwn(views,key)?key:validation[h].key)
}
ui.hand.onchange=()=>hand(ui.hand.value)
const q=new URLSearchParams(location.search)
await hand(Object.hasOwn(names,q.get('hand'))?q.get('hand'):'brainco',q.get('pose'))
