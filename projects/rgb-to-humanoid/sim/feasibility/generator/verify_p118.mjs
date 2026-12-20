import {chromium} from 'playwright'
import assert from 'node:assert/strict'
const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
try{
 const p=await browser.newPage({viewport:{width:390,height:820}})
 await p.goto(process.argv[2]+'/projects/rgb-to-humanoid/sim/feasibility/p118.html')
 await p.locator('#rows tr').nth(8).waitFor()
 for(const [g,n] of [['95.25',6],['85.05',6],['100',5]]){
  await p.selectOption('#mass',g)
  await p.selectOption('#hand','brainco')
  assert.equal(await p.locator('#summary tr').last().locator('td').nth(2).textContent(),n+'/9')
  assert.equal(await p.locator('#rows tr').count(),9)
 }
 assert.ok(await p.evaluate(()=>document.body.scrollWidth<=innerWidth))
 console.log('P118 passed')
}finally{await browser.close()}
