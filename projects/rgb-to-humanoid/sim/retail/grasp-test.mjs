// Run with Node from any directory. Uses the same MuJoCo WASM as the browser.
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {build} from './grip.mjs'
const read=name=>readFileSync(new URL(name,import.meta.url),'utf8')
const sim=await build(read('grasp.xml'),JSON.parse(read('seed.json')))
function run(adapt){
 sim.begin(adapt)
 const touches=new Set()
 for(let k=0;k<10000&&sim.state.run;k++){
  sim.step()
  if(k%25===0&&sim.state.phase==='Lift'&&sim.contacts()===2)touches.add(sim.state.cycle)
 }
 if(adapt){
  assert.equal(sim.state.phase,'Stack complete')
  assert.equal(touches.size,3)
  for(let k=0;k<1500;k++)sim.step()
  for(let i=0;i<3;i++){
   const [x,y,z]=sim.pos(i)
   assert(Math.hypot(x-.484,y-.14,z-1.028-.036*i)<.012)
  }
 }
 return sim.state.phase
}
for(const x of [0,-.03,.03])for(const y of [0,-.03,.03]){
 sim.reset()
 // Set initial conditions only. No object position writes during the trial.
 for(let j=0;j<3;j++){sim.D.qpos[45+7*j]+=x;sim.D.qpos[46+7*j]+=y}
 for(let i=0;i<200;i++)sim.step()
 console.log(x,y,run(true))
}
for(const adapt of [true,false]){
 sim.reset()
 sim.drag={i:0,p:[.359,-.008]}
 for(let i=0;i<260;i++)sim.step()
 sim.drag=null
 const shift=sim.pos(0)[1]+.04
 assert(Math.abs(shift-.03)<.002)
 const result=run(adapt)
 console.log({adapt,shift,result})
 if(!adapt)assert.equal(result,'Grasp missed')
}
