import {chromium} from 'playwright'
import assert from 'node:assert/strict'
const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
const base=process.argv[2]+'/projects/rgb-to-humanoid/sim/feasibility/'
try{
 const page=await browser.newPage()
 await page.goto(base+'method.html')
 const samples=await page.evaluate(async()=>{
  const {directions,lengthFor}=await import('./paths.mjs?v=41')
  const {fit,applyFit}=await import('./contact-ik.mjs?v=41')
  const {default:load}=await import('../mujoco.js')
  const mj=await load(),json=async f=>(await fetch(f)).json(),sites=await json('primitives/sites.json'),results=[]
  for(const [sku,targets] of Object.entries(sites)){
   for(const hand of ['dex1','dex3','brainco']){
    const t=targets[1],p=await json('primitives/web/'+sku+'-'+hand+'-0.json')
    const plans=[]
    for(const method of ['contact','huro','directional','orientation']){
     const r=await fit(mj,p,sku,hand,{...t,z:t.z-.3},method)
     const copy=structuredClone(p)
     applyFit(copy,sku,t,r,hand)
     const keys=copy.plans[0].keys
     if(keys[0].length!==p.adr.length||keys[2][3]!==r.close[0])throw Error('Wrong command size')
     for(const site of targets){
     const model=site.side?await json('primitives/web/'+sku+'-'+hand+'-'+site.side+'.json'):p
     const ref=await fit(mj,model,sku,hand,site,method)
     if(method==='huro'&&ref.screen?.mu!==.48)throw Error('Reference plan missing')

     const checked=structuredClone(model)
     applyFit(checked,sku,site,ref,hand)
     const [x,y,z]=ref.shift
     const expected=sku==='beef-profile'&&hand!=='dex1'?[y,-x,z]:site.side?[site.side*z,y,-site.side*x]:[x,y,z]
     const first=checked.plans[0].keys[0]
     if(method==='orientation'){
      for(let j=0;j<3;j++)expected[j]+=ref.entry[j]+ref.wrist.shift[j]
      const compiled=mj.MjModel.from_xml_string(checked.xml)
      try{
       for(const [prefix,t] of Object.entries(ref.wrist.transforms)){
        const j=prefix?first.length/2:0
        const id=compiled.jnt_bodyid[model.adr[j]]
        const quat=compiled.body_quat.slice(4*id,4*id+4)
        if(Math.abs(Math.abs(quat.reduce((s,v,k)=>s+v*t.quat[k],0))-1)>1e-8)throw Error('Wrong compiled wrist rotation')
        for(let k=0;k<3;k++){
         const axis=compiled.jnt_axis.slice(3*model.adr[j+k],3*model.adr[j+k]+3)
         if(axis.some((v,i)=>Math.abs(v-t.axes[k][i])>1e-8))throw Error('Wrong slide axis')
        }
       }
      }finally{compiled.delete()}
     }
     if(method==='directional'){
      const paths=directions(sku,site)
      for(const [i,probe] of ref.probes.entries()){
       const path=paths[Math.floor(i/2)]
       if(path.direction!==probe.direction||path.entry.some((x,j)=>Math.abs(x-probe.entry[j])>1e-9))throw Error('Path mismatch')
      }
      const width=first.length/(sku==='p123'?2:1)
      for(let j=0;j<first.length;j+=width){
       const diff=first.slice(j,j+3).map((x,k)=>x-checked.plans[0].keys[1][j+k])
       if(Math.abs(Math.hypot(...diff)-lengthFor(sku,site))>1e-9)throw Error('Travel mismatch')
      }
      for(let j=0;j<3;j++)expected[j]+=ref.entry[j]
     }
     if(expected.some((a,j)=>Math.abs(first[j]-model.plans[0].keys[0][j]-a)>1e-10))throw Error('Wrist frame mismatch')
     if(ref.open.some((a,j)=>first[j+3]!==a))throw Error('Preshape mismatch')
     }
     plans.push(r)
    }
    results.push({sku,hand,plans})
   }
  }
  return results
 })
 assert.equal(samples.length,15)
 for(const {plans} of samples){
  assert.notDeepEqual(plans[0].close,plans[1].close)
  for(const plan of plans)assert.ok(plan.shift.every(v=>Math.abs(v)<=.012))
 }
 console.log(samples.length,'hand and product combinations verified on custom and reference targets')
}finally{await browser.close()}
