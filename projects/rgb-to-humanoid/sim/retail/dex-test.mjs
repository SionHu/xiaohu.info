// Node regression test, using the browser's MuJoCo WASM and control loop.
import {build} from './dex.mjs'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const read=f=>readFileSync(new URL(f,import.meta.url),'utf8')
const sim=await build(read('dex.xml'),JSON.parse(read('dex.json')),JSON.parse(read('steps.json')),JSON.parse(read('task.json')))
const steps=n=>{for(let i=0;i<n;i++)sim.step()}
for(const mode of process.argv.length>2?process.argv.slice(2):['slick','normal','shift']){
 sim.reset()
 if(mode==='shift'){
  sim.drag={i:0,p:[.33,-1.167]}
  steps(260);sim.drag=null
 }
 steps(200)
 const start=sim.pos(0)
 sim.begin(true,mode==='slick')
 const touched=new Set()
 for(let k=0;k<140000&&sim.state.run;k++){
  sim.step()
  if(k%25===0&&sim.state.phase==='Lift'&&sim.contacts()===3)touched.add(sim.state.cycle)
 }
 const {phase,placed}=sim.state
 console.log({mode,start,phase,placed,threePadLifts:touched.size})
 if(mode==='slick'){assert.equal(placed,0);assert.equal(phase,'Grip lost');continue}
 assert.equal(phase,'Stack complete');assert.equal(touched.size,24)
 steps(1500)
 for(let i=0;i<24;i++){
  const [x,y,z]=sim.pos(i)
  assert(Math.hypot(x-.498,y-.01-Math.floor(i/5)*.089)<.021&&Math.abs(z-.948-.036*(i%5))<.009)
 }
}
