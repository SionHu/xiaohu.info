import {chromium} from 'playwright'
import assert from 'node:assert/strict'
const base=process.argv[2]+'/projects/rgb-to-humanoid/'
const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
try{
 const page=await browser.newPage({viewport:{width:1420,height:940}})
 const errors=[]
 page.on('pageerror',e=>{console.error(e);errors.push(e.message)})
 page.on('response',r=>{if(r.status()>=400&&r.url().includes('/sim/'))errors.push(r.url())})
 const f=s=>page.frameLocator('#simulator').locator(s)
 const ready=()=>f('#play:enabled').waitFor({timeout:18000})
 for(const id of ['p010','p046']){
  await page.goto(base+'?scene=feasibility&sku='+id+'&hand=dex3')
  await ready()
  assert.equal(await f('#package').inputValue(),id)
  assert.equal(await f('#matrix button').count(),9)
  await f('#best').click();await ready()
  console.log(id,await f('#summary').innerText(),await f('#metrics').innerText())
  assert.match(await f('#metrics').innerText(),/Stable placement/)
  await f('#time').fill('52')
  if(process.env.CAPTURE)await page.screenshot({path:'/tmp/'+id+'-feas.jpg'})
  for(let i of [0,1,2]){
   await f('#counts button').nth(i).click();await ready()
   await f('#wire').click()
   await f('#matrix button').nth(0).click();await ready()
   assert.equal(await f('#problem').innerText(),'')
  }
  await page.locator('.tabs button').filter({hasText:'SKU catalog'}).click()
  await f('#score').filter({hasText:'/ 90'}).waitFor({state:'attached'})
  assert.equal(await f('#picker').inputValue(),id)
 }
 await page.goto(base+'?scene=catalog&sku=p123')
 await f('#rear').click()
 if(process.env.CAPTURE){await page.waitForTimeout(600);await page.screenshot({path:'/tmp/dog-rear.jpg'})}
 await page.goto(base+'?scene=feasibility&sku=p123')
 await f('.start:enabled').waitFor()
 assert.deepEqual(errors,[])
}finally{await browser.close()}
