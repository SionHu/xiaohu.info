import {chromium} from 'playwright'
import assert from 'node:assert/strict'
const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
const base=process.argv[2]+'/projects/rgb-to-humanoid/sim/feasibility/'
try{
 const page=await browser.newPage()
 await page.goto(base+'method.html')
 const samples=await page.evaluate(async()=>{
  const {fit,applyFit}=await import('./contact-ik.mjs?v=37')
  const {default:load}=await import('../mujoco.js')
  const mj=await load(),json=async f=>(await fetch(f)).json(),sites=await json('primitives/sites.json'),results=[]
  for(const [sku,targets] of Object.entries(sites)){
   for(const hand of ['dex1','dex3','brainco']){
    const t=targets[1],p=await json('primitives/web/'+sku+'-'+hand+'-0.json')
    const plans=[]
    for(const method of ['contact','huro']){
     const r=await fit(mj,p,sku,hand,{...t,z:t.z-.3},method)
     const copy=structuredClone(p)
     applyFit(copy,sku,t,r)
     const keys=copy.plans[0].keys
     if(keys[0].length!==p.adr.length||keys[2][3]!==r.close[0])throw Error('Wrong command size')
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
 console.log(samples.length,'hand and product combinations verified on custom targets')
}finally{await browser.close()}
