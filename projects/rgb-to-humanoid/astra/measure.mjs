// Run with Node from a checkout. Uses the same MuJoCo WASM engine as the viewer.
// Pass --write to regenerate the article's chart.
import fs from 'node:fs'
import {create} from '../sim/engine.mjs'
const read = name => fs.readFileSync(new URL('../sim/'+name,import.meta.url))
const floats = name => new Float32Array(Uint8Array.from(read(name)).buffer)
const traces = {}
for(const hand of ['dex3','brainco','dex1']){
  const file = (ext,base) => (hand==='dex3'?base:hand)+'.'+ext
  const plan = JSON.parse(read(file('json','plan')))
  const sim = await create(String(read(file('xml','scene'))),plan,
    floats(file('bin','motion')),floats(hand+'-contact.bin'))
  sim.assist=false
  sim.seek(0)
  const {D,M,stride}=sim, start=D.qpos[stride+2]
  const stats=plan.events.map(e=>({action:e.title,start:e.t,run:0,longestMs:0,peakMm:0}))
  traces[hand]=[]
  for(let step=1;step<=Math.round(sim.end*250);step++){
    sim.step()
    if(D.qfrc_applied.subarray(stride-1).some(x=>x!==0))throw Error('Direct force on a prop')
    const list=D.contact, contacts=new Map()
    for(let j=0;j<D.ncon;j++){
      const c=list.get(j), pad=Math.min(c.geom1,c.geom2)
      const id=M.geom_bodyid[Math.max(c.geom1,c.geom2)]-sim.prop
      if(sim.padIds.includes(pad)&&id>=0&&id<plan.names.length&&sim.normalForce(j)>.01){
        if(!contacts.has(id))contacts.set(id,new Set())
        contacts.get(id).add(pad)
      }
      c.delete()
    }
    list.delete()
    if(step<=2000&&step%10===0)traces[hand].push([Math.round((D.qpos[stride+2]-start)*1000),contacts.get(0)?.size||0])
    plan.events.forEach((e,i)=>{
      if(sim.time<e.t||sim.time>=e.u)return
      const row=stats[i],z=D.qpos[stride+7*e.i+2]
      row.base??=z
      row.run=contacts.get(e.i)?.size>=2&&z-row.base>.03?row.run+4:0
      if(row.run){
        row.longestMs=Math.max(row.run,row.longestMs)
        row.peakMm=Math.max(row.peakMm,Math.round((z-row.base)*1000))
      }
    })
  }
  console.log(hand)
  console.table(stats.filter(row=>row.longestMs>=200).map(({action,start,longestMs,peakMm})=>({action,start,longestMs,peakMm})))
}
if(process.argv.includes('--write'))fs.writeFileSync(new URL('traces.json',import.meta.url),JSON.stringify(traces))
