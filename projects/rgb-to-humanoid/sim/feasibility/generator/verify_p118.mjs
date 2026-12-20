import {chromium} from 'playwright'
import assert from 'node:assert/strict'
const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
try{
 const p=await browser.newPage({viewport:{width:390,height:820}})
 const errors=[]
 p.on('pageerror',e=>{errors.push(e.message);console.log(e.message)})
 await p.goto(process.argv[2]+'/projects/rgb-to-humanoid/sim/feasibility/p118.html')
 const ready=()=>p.locator('#play:enabled').waitFor({timeout:15000})
 await ready()
 assert.ok(await p.evaluate(()=>document.body.scrollWidth<=innerWidth))
 await p.setViewportSize({width:1100,height:1080})
 await p.screenshot({path:'/tmp/can50.jpg'})
 for(const [g,n] of [['95.25',6],['85.05',6],['100',5]]){
  await p.selectOption('#mass',g)
  await ready()
  assert.equal(await p.locator('#summary tr').last().locator('button').first().textContent(),n+'/9')
  assert.equal(await p.locator('#rows tr').count(),9)
  for(let i=0;i<6;i++){
   await p.locator('#summary button').nth(i).click()
   await ready()
   if(i%2)assert.equal(await p.locator('#summary button').nth(i).innerText(),'9/9')
  }
 }
 await p.locator('#rows tr').nth(7).click()
 await ready()
 await p.locator('#play').click()
 await p.locator('#time').filter({hasText:'1.90 s'}).waitFor({timeout:30000})
 assert.deepEqual(errors,[])
 await p.selectOption("#gap","220")
 assert.equal(await p.locator("#shelfRows button").count(),12)
 assert.equal(await p.locator("#shelfRows button").last().innerText(),"0/17")
 console.log('P118 passed')
}finally{await browser.close()}
await import('./verify_atlas.mjs')
