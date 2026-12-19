import load from '../../mujoco.js'
import {compile} from '../trial-engine.mjs'
import fs from 'node:fs'
const mj=await load()
for(const sku of process.argv.slice(2)){
 const read=f=>JSON.parse(fs.readFileSync('../primitives/'+f+'.json'))
 const data=read(sku)
 for(const n of ['dex1','dex3','brainco']){
  const site=data.sites[0],p=read('web/'+sku+'-'+n+'-0'),solver=compile(mj,p,sku,n)
  const c=data.cases.find(c=>c.hand===n&&c.site===site.name&&c.mu===.35&&!c.offset)
  const start=Date.now(),r=solver.run(site,.35,0)
  console.log(sku,n,Date.now()-start,...[c,r].map(t=>[t.decision,t.runs[0].status,t.runs[0].lift.toFixed(1),t.runs[0].rate.toFixed(3)].join('/')))
  solver.dispose()
 }
}
