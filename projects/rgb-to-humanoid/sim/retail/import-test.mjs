// node import-test.mjs
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {build} from './dex.mjs'
import {analyze,retarget} from './tracks.mjs'
const read=f=>readFileSync(new URL(f,import.meta.url),'utf8'),json=f=>JSON.parse(read(f))
const task=json('bottle.json')
assert.equal(analyze([],1).events.length,0)
const test=task.events[0].points.map(b=>({t:b.t,hands:[],boxes:[b]}))
const still=test.map(f=>({...f,boxes:[test[0].boxes[0]]}))
assert.equal(analyze(still,task.duration).events.length,0)
const demo=retarget(analyze(test,task.duration),'test')
assert.equal(demo.events.length,1)
assert.equal(demo.shape,'bottle')
const s=await build(read('dex.xml'),json('dex.json'),json('steps.json'),demo)
for(let k=0;k<200;k++)s.step()
s.begin()
for(let k=0;k<10000&&s.state.run;k++)s.step()
assert.equal(s.lifts.size,1)
assert.equal(s.state.placed,1)
assert(s.samples.some(x=>x.phase==='Lift'&&Math.min(...x.padNormalN)>.01))
for(let k=0;k<1500;k++)s.step()
assert(Math.hypot(...s.pos(0).map((x,i)=>x-s.destination(0)[i]))<.021)
console.log(s.state.phase,s.pos(0))
