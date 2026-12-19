import {chromium} from 'playwright'
const b=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
try{
 const base=process.argv[2]+'/projects/rgb-to-humanoid/sim/feasibility/'
 const p=await b.newPage()
 await p.goto(base+'editor.html')
 p.on('console',m=>console.log(m.text().slice(0,180)))
 await p.evaluate(async ids=>{
 for(const sku of ids){
  const report=await fetch('primitives/'+sku+'.json').then(r=>r.json())
  const site=report.sites[1]
  await Promise.all(['dex1','dex3','brainco'].map(hand=>new Promise((ok,fail)=>{
   const w=new Worker('trial-worker.js',{type:'module'})
   let done=0,match=0,pass=0
   w.onerror=e=>fail(Error(e.message))
   w.onmessage=({data:{error,row}})=>{
    if(error)return fail(Error(error))
    const old=report.cases.find(c=>c.site===site.name&&c.hand===hand&&c.offset===row.offset&&c.mu===row.mu)
    if(row.decision===old.decision)match++
    if(['placed','stack'].includes(row.decision))pass++
    if(++done===1)console.log(sku,hand,row.decision,row.runs[0].lift.toFixed(1),row.runs[0].rate.toFixed(2))
    if(done===9){console.log('done',sku,hand,match,pass);w.terminate();ok()}
   }
   w.postMessage({sku,hand,site,engine:report.engine})
  })))
 }
 },process.argv.slice(3))
}finally{await b.close()}
