import {chromium} from 'playwright'
import assert from 'node:assert/strict'
const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
try{
 const p=await browser.newPage({viewport:{width:1250,height:980}})
 const errors=[]
 p.on('pageerror',e=>{errors.push(e.message);console.log(e.message)})
 const base=process.argv[2]+'/projects/rgb-to-humanoid/sim/feasibility/'
 await p.goto(base+'atlas.html?hand=dex1&pose=385')
 const ready=()=>p.locator('#play:enabled').waitFor()
 await ready()
 assert.equal(await p.locator('#validation tr').count(),3)
 assert.equal(await p.locator('#exceptions tr').count(),8)
 assert.equal(await p.locator('#directions button').count(),42)
 await p.screenshot({path:'/tmp/a53.jpg'})
 await p.locator('#force').fill('20')
 assert.deepEqual(await p.locator('#validation tr td:last-child').allTextContents(),['0/60','34/60','7/60'])
 for(const name of ['dex1','dex3','brainco']){
  await p.selectOption('#hand',name)
  await ready()
  await p.waitForURL(u=>u.searchParams.get('hand')===name)
  assert.equal(await p.locator('#stress tr').count(),7)
  await p.locator('#directions button').last().click()
  await p.locator('#stress button').first().click()
  await p.locator('#wire').check()
  await p.locator('#seek').fill('21')
  await p.locator('#pose').selectOption({index:7})
  assert.ok(await p.locator('#play').isDisabled())
  await p.locator('#pose').selectOption({index:1})
  await ready()
 }
 await p.locator('#play').click()
 await p.locator('#time').filter({hasText:'1.90 s'}).waitFor()
 await p.setViewportSize({width:390,height:850})
 await p.locator('#stage').scrollIntoViewIfNeeded()
 await p.screenshot({path:'/tmp/mobile53.jpg'})
 assert.ok(await p.evaluate(()=>document.body.scrollWidth<=innerWidth))
 assert.deepEqual(errors,[])
 console.log('Grasp atlas passed')
}finally{await browser.close()}
