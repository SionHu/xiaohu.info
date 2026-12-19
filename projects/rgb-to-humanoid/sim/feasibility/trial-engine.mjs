// MuJoCo WASM port of generator/{run,packaged,p123,primitives}.py.
// Only actuator commands change during a rollout. Objects start free and stay free.
const clamp=(x,a,b)=>Math.min(b,Math.max(a,x))
function ease(t){const a=clamp(t,0,1);return a*a*(3-2*a)}
function volume(q,cell){
 const [i,j,k,l]=cell
 const a=q[j]-q[i],b=q[j+1]-q[i+1],c=q[j+2]-q[i+2]
 const d=q[k]-q[i],e=q[k+1]-q[i+1],f=q[k+2]-q[i+2]
 return (b*f-c*e)*(q[l]-q[i])+(c*d-a*f)*(q[l+1]-q[i+1])+(a*e-b*d)*(q[l+2]-q[i+2])
}
function check(ok,why){if(!ok)throw Error(why)}
function pose(d,i){return [...d.xpos.slice(3*i,3*i+3),...d.xquat.slice(4*i,4*i+4)]}
export function compile(mj,p,sku,hand){
 check(mj.mj_versionString()===p.engine,'Engine version mismatch')
 const m=mj.MjModel.from_xml_string(p.xml)
 const can=sku==='beef-profile',dual=sku==='p123',flex=!!m.nflex,pack=!can&&!flex
 check([m.nq,m.nu,m.nbody,m.ngeom,m.nflexvert].every((n,i)=>n===p.count[i]),'Unexpected model topology')
 check(!m.nmocap&&m.actuator_forcelimited.every(Boolean)&&m.eq_type.every(x=>x===mj.mjtEq.mjEQ_JOINT.value),'Unexpected constraints')
 if(sku==='p062'){
  const elements=m.flex_elem,stiff=m.flex_stiffness
  check(stiff.length===24*p.cells.length,'Missing flex stiffness')
  for(let i=0;i<elements.length;i+=4){
   if(elements.slice(i,i+4).some(n=>n%7===0||n%7===6)){
    for(let j=0;j<24;j++)stiff[i*6+j]*=3
   }
  }
 }
 const cells=p.cells?.map(row=>row.map(i=>3*i)),rest=cells?.map(c=>volume(p.pts.flat(),c))
 const {item,adr,fi,speed,limits,pads}=p
 const ids=Array.from({length:item-1},(_,i)=>i+1).filter(i=>!pads.includes(i))
 const last=can?3500:flex?3700:5200,close=can?800:flex?850:1850
 const wrench=new mj.DoubleBuffer(6)
 function simulate(site,mu,offset,sub,capture){
  const plan=p.plans[sku==='p010'&&site.z===233?1:0],times=plan.times
  const keys=plan.keys.map(row=>{
   const r=row.slice()
   for(const i of dual?[0,adr.length/2]:[0]){
    r[i]+=site.x*.001;r[i+2]+=(site.z-plan.z)*.001
   }
   return r
  })
  m.opt.timestep=.001/sub
  check(m.opt.timestep===.001/sub,'Timestep setting failed')
  const bits=m.geom_contype,body=m.geom_bodyid
  for(let g=0;g<m.ngeom;g++)if(bits[g]===2)m.geom_friction[3*g]=mu
  const d=new mj.MjData(m)
  try{
   d.qpos.set(plan.q)
   adr.forEach((j,i)=>d.qpos[j]=keys[0][i])
   for(const j of p.off)d.qpos[j]=offset*.001
   mj.mj_forward(m,d)
   const init=d.contact
   let invalid=false
   for(let i=0;i<d.ncon;i++){const c=init.get(i);invalid||=c.dist<-.0001;c.delete()}
   init.delete()
   if(invalid)return {status:'initial overlap',lift:0,rate:0,held:0}
   let peak=0,pen=0,rate=0,held=0,load=0,force=0,deck=0,bilateral=0,stop=null,z=0,ratio=Infinity,frame
   const prev=fi.map(i=>keys[0][i]),links=new Set()
   let phase=0
   for(let k=0;k<=last;k++){
    if(k%5===0){
     const t=k*.001
     while(phase<7&&times[phase+1]<=t)phase++
     const a=ease((t-times[phase])/(times[phase+1]-times[phase]))
     const u=d.ctrl,q=d.qpos
     for(let i=0;i<u.length;i++)u[i]=keys[phase][i]+a*(keys[phase+1][i]-keys[phase][i])
     if(!can){
      const dx=.12*(ease((t-(pack?2.16:1.16))/.73)+ease((t-(pack?2.50:1.50))/.73))-.24*ease((t-(pack?2.30:1.30))/.80)
      u[0]+=dx
      if(dual)u[adr.length/2]+=dx
     }
     if(pack){
      const error=()=>Math.hypot(u[0]-q[0],u[1]-q[1],u[2]-q[2])
      if(!stop&&k<=1450&&force>0&&(error()>.003||load>40))stop=q.slice(0,3)
      if(stop){
       for(let i=0;i<3;i++)u[i]=stop[i]+(keys[0][i]-stop[i])*ease((t-1.45)/1.45)
       u.set(keys[0].slice(3),3)
      }
      const divisor=Math.max(1,error()/.003)
      for(let i=0;i<3;i++)u[i]=q[i]+(u[i]-q[i])/divisor
     }
     for(let j=0;j<fi.length;j++){
      const i=fi[j],gap=hand==='dex1'?.004:.25,pos=q[adr[i]],step=.005*speed[j]
      const target=clamp(pack?clamp(u[i],pos-gap,pos+gap):u[i],...limits[j])
      prev[j]+=clamp(target-prev[j],-step,step)
      u[i]=prev[j]
     }
    }
    for(let i=0;i<sub;i++)mj.mj_step(m,d)
    const vel=d.qvel
    for(let j=0;j<fi.length;j++)rate=Math.max(rate,Math.abs(vel[adr[fi[j]]])/speed[j])
    if(k%5)continue
    const snap=capture&&k===close,contacts=[]
    if(flex){
     const v=d.flexvert_xpos
     z=Infinity
     for(let i=2;i<v.length;i+=3)z=Math.min(z,v[i]-.004)
     for(let i=0;i<cells.length;i++)ratio=Math.min(ratio,volume(v,cells[i])/rest[i])
    }else if(pack){
     const rot=d.geom_xmat,size=m.geom_size,pos=d.geom_xpos
     z=Infinity
     for(let i=0;i<bits.length;i++)if(bits[i]===1){
      const a=9*i+6,b=3*i
      const span=m.geom_type[i]===5?Math.hypot(rot[a],rot[a+1])*size[b]:Math.abs(rot[a])*size[b]+Math.abs(rot[a+1])*size[b+1]
      z=Math.min(z,pos[b+2]-span-Math.abs(rot[a+2])*size[b+(m.geom_type[i]===5?1:2)])
     }
    }else z=d.xpos[3*item+2]-.018415
    if(can||k>=close)peak=Math.max(peak,z)
    links.clear();force=0
    const list=d.contact
    for(let j=0;j<d.ncon;j++){
     const c=list.get(j)
     let g=c.geom1,h=c.geom2
     if(bits[h]===2)[g,h]=[h,g]
     if(bits[g]===2&&(can||(flex?h<0:bits[h]===1))){
      pen=Math.max(pen,-c.dist)
      if(can&&bits[h]===4)deck++
      if(!can||body[h]===item){
       mj.mj_contactForce(m,d,j,wrench)
       const f=wrench.GetView()[0]
       if(f>.01||can)force+=f
       if(f>.01){
        links.add(pads.includes(body[g])?m.body_parentid[body[g]]:body[g])
        if(snap)contacts.push(Array.from(c.pos))
       }
      }
     }
     c.delete()
    }
    list.delete()
    load=Math.max(load,force)
    if(k>=(can?1200:pack?2300:1300)&&k<(can?1900:pack?3100:2100)){
     if(dual&&[...links].some(i=>i<=ids.length/2)&&[...links].some(i=>i>ids.length/2))bilateral++
     if(links.size>=2&&(can?z+.018415>.08:z>.02))held++
    }
    if(snap){
     const shape=flex?p.pts.map((_,i)=>Array.from(d.flexvert_xpos.slice(3*i,3*i+3))):Array.from({length:m.nbody-item},(_,i)=>pose(d,item+i))
     frame=[ids.map(i=>pose(d,i)),shape,contacts,+force.toFixed(2),pads.map(i=>pose(d,i))]
    }
   }
   check(Math.abs(d.time-(last+1)*.001)<1e-6&&d.qpos.every(Number.isFinite)&&Number.isFinite(rate),'Unstable rollout')
   check(!d.xfrc_applied.some(Boolean)&&!d.qfrc_applied.some(Boolean)&&!d.qfrc_actuator.slice(m.body_dofadr[item]).some(Boolean),'Unexpected object force')
   let status,error
   if(can){
    const a=d.xpos.slice(-6),r=d.xmat.slice(-18)
    error=Math.hypot(a[3]-a[0],a[4]-a[1])
    const ok=Math.abs(a[5]-.03683*1.5)<.002&&error<.008&&Math.hypot(a[0]-.18,a[1])<.008&&Math.min(r[8],r[17])>.99&&Math.hypot(...d.qvel.slice(-12))<.1
    status=ok&&held>=130&&pen<.002&&!deck?'stack':pen>=.002||deck?'collision':held>=130?'unsettled':peak>.02?'slip':'miss'
   }else{
    const v=d.flexvert_xpos
    const coord=j=>flex?p.weights.reduce((s,w,i)=>s+w*v[i*3+j],0):d.subtree_com[3*item+j]
    error=Math.hypot(coord(0)-.24,coord(1))
    const slow=d.qvel.slice(m.body_dofadr[item]).every(x=>Math.abs(x)<.1)
    const stable=flex?v.some((x,i)=>i%3===2&&x>.24)&&z<.005:d.xmat[item*9+8]>.97&&Math.abs(z)<.005&&!links.size
    status=pen>=.002?'overlap':stop?'blocked':held>=145&&error<.025&&stable&&slow?'placed':peak<.02?'miss':held<145?'slip':'unsettled'
   }
   return {status,lift:peak*1000,rate,held,force:load,error:error*1000,overlap:pen*1000,bilateral,volume:flex?ratio:1,frame}
  }finally{d.delete()}
 }
 return {run(site,mu,offset){
  const a=simulate(site,mu,offset,1,mu===.35&&offset===0),b=simulate(site,mu,offset,2,false)
  const reason=[a,b].some(r=>r.status==='initial overlap')?'Initial overlap':Math.min(a.volume,b.volume)<=0?'Flex inversion':Math.max(a.rate,b.rate)>1?'Joint speed':a.status!==b.status?'Timestep disagreement':dual&&a.status==='placed'&&Math.min(a.bilateral,b.bilateral)<145?'Bilateral contact':''
  return {hand,site:site.name,mu,offset,decision:reason?'review':a.status,reason,runs:[a,b]}
 },dispose(){wrench.delete();m.delete()}}
}
