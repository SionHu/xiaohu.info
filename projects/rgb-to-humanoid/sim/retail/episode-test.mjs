// node episode-test.mjs 42
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {build} from './dex.mjs'
import {scenario} from './scenario.mjs'
const read=f=>readFileSync(new URL(f,import.meta.url),'utf8'),json=f=>JSON.parse(read(f))
const env=scenario(Number(process.argv[2]??42)),task=json('task.json')
const sim=await build(read('dex.xml'),json('dex.json'),json('steps.json'),task,env)
assert.equal(sim.M.body_mass[45],env.mass)
for(let i=0;i<200;i++)sim.step()
sim.begin()
for(let i=0;i<140000&&sim.state.run;i++)sim.step()
const {samples,lifts,state}=sim
console.log({seed:env.seed,status:state.phase,placed:state.placed,lifts:lifts.size,samples:samples.length})
assert.equal(state.phase,'Stack complete')
assert.equal(lifts.size,24)
for(let i=0;i<samples.length;i++){
 const s=samples[i]
 assert(s.t>(samples[i-1]?.t??-1)&&s.sourceTime>=(samples[i-1]?.sourceTime??0))
 assert.equal(s.qpos.length,218)
 assert.equal(s.fingerTargets.length,7)
 assert.equal(s.goal[2],+(.948+env.shelf+.036*(task.events[s.can-1].row-1)).toFixed(6))
}
for(let i=0;i<1500;i++)sim.step()
for(let i=0;i<24;i++){
 const goal=sim.destination(i)
 assert(Math.hypot(...sim.pos(i).map((v,j)=>v-goal[j]))<.022)
}
