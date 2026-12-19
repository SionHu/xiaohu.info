import {applyOrientation} from './orientation.mjs?v=41'
// Fit a hand to an edited target before stepping dynamics. No simulator observations enter the solve.
const clamp=(x,l,h)=>Math.min(h,Math.max(l,x))
const sumsq=a=>a.reduce((s,x)=>s+x*x,0)
function interp(z,x,y){
 const j=x.findIndex(a=>z<=a)
 return j<0?y.at(-1):j===0?y[0]:y[j-1]+(y[j]-y[j-1])*(z-x[j-1])/(x[j]-x[j-1])
}
function depth(sku,{x,z},hand){
 if(sku==='p123'){
  const heights=[4,66,128,190,252,314],w=interp(z,heights,[94,98,98,96,94,90])
  return interp(z,heights,[50,54,53,49,34,10])*(1-.30*((hand==='dex1'?57:52)/w)**2)
 }
 if(sku==='p062')return interp(z,[4,44,108,172.6,237.2,301.2,341.2],[9,24,34,35,34,24,9])*(1-.38*(x/80)**2)
 if(sku==='p010'){
  const [w,d]=z<206?[48,48]:z<220?[31,31]:z<248?[10,10]:z<252?[23,9]:[42,15]
  return z>=248?d:d*Math.sqrt(Math.max(0,1-(x/w)**2))
 }
 return sku==='p046'?39.5:33.02
}
// Bounded damped least squares with a small dense normal system.
function solve(fn,initial,bounds){
 let v=initial,lambda=.01
 for(let k=0;k<65;k++){
  const y=fn(v),err=sumsq(y)
  const jac=v.map((_,j)=>{
   const w=v.slice();w[j]+=1e-6
   return fn(w).map((x,i)=>(x-y[i])/1e-6)
  })
  const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0)
  const A=jac.map((col,i)=>[...jac.map((c,j)=>dot(col,c)*(i===j?1+lambda:1)+(i===j?1e-8:0)),-dot(col,y)])
  for(let i=0;i<v.length;i++){
   const p=A[i][i]
   for(let j=i;j<=v.length;j++)A[i][j]/=p
   for(let r=0;r<v.length;r++)if(r!==i){
    const f=A[r][i]
    for(let j=i;j<=v.length;j++)A[r][j]-=f*A[i][j]
   }
  }
  const step=v.map((x,i)=>A[i].at(-1))
  let accepted=false
  for(let s=1;s>=1/64;s/=2){
   const next=v.map((x,i)=>clamp(x+s*step[i],...bounds[i]))
   const improvement=err-sumsq(fn(next))
   if(improvement>0){
    v=next;accepted=true;lambda=Math.max(1e-5,lambda*.5)
    if(improvement<1e-9)return v
    break
   }
  }
  if(!accepted){lambda*=10;if(lambda>1e6)break}
 }
 if(!v.every(Number.isFinite))throw Error('Invalid IK solution')
 return v
}
async function read(path){
 const r=await fetch(path+'?v=41')
 if(!r.ok)throw Error('Could not load '+path)
 return r.json()
}
export async function fit(mj,p,sku,hand,site,method){
 const refs=await read('primitives/sites.json')
 const index=refs[sku].findIndex(s=>['x','z','side'].every(k=>s[k]===site[k]))
 if(method==='orientation'){
  const frames=(await read('strategies/wrists.json'))[sku+'-'+hand+'-'+site.side]
  if(index<0)return {...await fit(mj,p,sku,hand,site,'contact'),frames}
  const plan=(await read('strategies/'+sku+'-poses.json'))[hand][index]
  const wrist=frames.find(f=>f.angle.join()===plan.angle.join())
  if(!wrist)throw Error('Missing wrist calibration')
  return {...plan,wrist}
 }
 if(index>=0&&method==='directional')return (await read('strategies/'+sku+'-paths.json'))[hand][index]
 if(index>=0)return (await read('strategies/'+sku+'-plans.json'))[method][hand][index]
 const [contacts,top,prior]=await Promise.all([read('strategies/contacts.json'),read('primitives/web/p046-'+hand+'-0.json'),method==='huro'?read('strategies/priors.json'):null])
 const h=contacts[hand],patch=sku==='p062'?h.pads:h.anchors
 const m=mj.MjModel.from_xml_string(top.xml),d=new mj.MjData(m)
 try{
  const fk=q=>{
   d.qpos.set(h.origin)
   q.forEach((v,i)=>d.qpos[top.adr[i+3]]=v)
   for(const [i,j,g,b] of h.mimic)d.qpos[i]=d.qpos[j]*g+b
   mj.mj_kinematics(m,d)
   return h.ids.map((id,i)=>[0,1,2].map(axis=>d.xpos[id*3+axis]+patch[i].reduce((s,v,k)=>s+v*d.xmat[id*9+3*axis+k],0)))
  }
  const half=depth(sku,site,hand)/1000
  const target=fk(h.close).map(([x],i)=>{
   const can=sku==='beef-profile',radius=can?Math.sqrt(Math.max(.012**2,half*half-x*x)):half
   return [can?clamp(x,-.91*half,.91*half):x,(i?1:-1)*Math.max(.001,radius-(hand==='dex1'?.005:.007)),0]
  })
  const unit=hand==='dex1'?.022:.55,limit=sku==='p123'?.002:.009
  const keys=p.plans[sku==='p010'&&site.z===233?1:0].keys
  const neutral=top.limits.map((l,i)=>clamp(keys[2][i+3],...l))
  const human=prior?.[sku][hand]
  const goal=human&&neutral.map((_,j)=>human.reduce((s,a)=>s+a[j]/human.length,0))
  const start=neutral.map((x,i)=>goal?x*.65+.35*goal[i]:x)
  const residual=v=>{
   const q=v.slice(3)
   const e=fk(q).flatMap((pt,i)=>{
    const w=!i?Math.sqrt(target.length-1):hand==='brainco'&&sku==='beef-profile'&&i===4?.25:1
    return pt.map((x,j)=>w*[55,185,90][j]*(x+v[j]-target[i][j]))
   })
   e.push(85*v[0],60*v[1],65*v[2],...q.map((x,i)=>.36*(x-neutral[i])/unit))
   if(goal)e.push(...q.map((x,i)=>.85*(x-goal[i])/unit))
   return e
  }
  const v=solve(residual,[0,0,0,...start],[[-limit,limit],[-.012,.012],[-.012,.012],...top.limits])
  return {shift:v.slice(0,3),close:v.slice(3),target}
 }finally{d.delete();m.delete()}
}
export function applyFit(p,sku,site,plan,hand){
 if(plan.wrist)applyOrientation(p,plan.wrist)
 const [x,y,z]=plan.shift,s=site.side
 const delta=sku==='beef-profile'&&hand!=='dex1'?[y,-x,z]:s?[s*z,y,-s*x]:[x,y,z]
 const length=p.adr.length/(sku==='p123'?2:1)
 if(plan.close.length!==length-3||!plan.close.every((v,j)=>v>=p.limits[j][0]&&v<=p.limits[j][1]))throw Error('Invalid joint command')
 if(plan.screen&&!plan.browserSearch){
  if(!plan.open.every((v,j)=>v>=p.limits[j][0]&&v<=p.limits[j][1]))throw Error('Invalid preshape')
  for(const {q} of p.plans){
   // Preserve free-object state. Copy only passive hand joints before start.
   for(let i=0;i<plan.initial.length;i++)if(!p.adr.includes(i)&&q[i]!==plan.initial[i]){
    if(i>=Math.min(...p.off)-1)throw Error('Invalid initial joint')
    q[i]=plan.initial[i]
   }
  }
 }
 for(const {keys} of p.plans)for(const [i,row] of keys.entries()){
  for(let j=0;j<row.length;j+=length){
   row[j]+=j?-delta[0]:delta[0];row[j+1]+=delta[1];row[j+2]+=delta[2]
   if(i===0&&plan.entry){
    row[j]+=j?-plan.entry[0]:plan.entry[0]
    row[j+1]+=plan.entry[1];row[j+2]+=plan.entry[2]
   }
   if(i>=2&&i<=5)row.splice(j+3,plan.close.length,...plan.close)
   else if(plan.screen&&!plan.browserSearch)row.splice(j+3,plan.open.length,...plan.open)
  }
 }
}
