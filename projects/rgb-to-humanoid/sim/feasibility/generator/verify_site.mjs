// Run with Node, Playwright and Chrome against the root of the site.
import {chromium} from 'playwright'
import assert from 'node:assert/strict'
const base=process.argv[2]+'/projects/rgb-to-humanoid/'
const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
try{
 const page=await browser.newPage({viewport:{width:1400,height:960}})
 const errors=[]
 page.on('request',r=>{
  if(/p062\/(revised|pillow|discovery)\//.test(r.url()))errors.push('Retired hand attachment '+r.url())
 })
 page.on('pageerror',e=>errors.push(e.message))
 page.on('response',r=>{if(r.status()>=400&&r.url().includes('/sim/'))errors.push(r.status()+' '+r.url())})
 const f=s=>page.frameLocator('#simulator').locator(s)
 const get=async path=>{
  const response=await page.request.get(base+'sim/feasibility/'+path)
  assert.equal(response.status(),200)
  return response.json()
 }
 const {items}=await get('inventory.json')
 await page.goto(base+'?scene=catalog&sku=p062')
 const options=async selector=>{
  await f(selector+' option').nth(items.length-1).waitFor({state:'attached'})
  const values=await f(selector+' option').evaluateAll(list=>list.map(o=>o.value))
  assert.deepEqual(values.sort(),items.map(c=>c.id).sort())
 }
 await options('#picker')
 for(const {id,sku,trials} of items){
  await f('#picker').selectOption(id,{force:true})
  await f('#name').filter({hasText:sku}).waitFor()
  await f('#msg').filter({hasText:/^$/}).waitFor({state:'attached'})
  if(!trials)assert.match(await f('#score').innerText(),/No feasibility trials/)
  if(await f('#rear').isVisible()){await f('#rear').click();await f('#reset').click()}
 }
 for(const [id,selector] of [['p062','.package'],['beef-profile','#sku']]){
  await page.goto(base+'?scene=feasibility&sku='+id)
  await options(selector)
 }
 await page.goto(base+'?scene=retail&mode=affordance&sku=p062&hand=dex1&site=4&offset=0&mu=0.65')
 await f('#play:enabled').waitFor({timeout:10000}).catch(async e=>{console.log(errors,await f('#problem').innerText());throw e})
 assert.equal(await f('#site option').count(),3)
 await f('#site').selectOption('2')
 await f('#play:enabled').waitFor()
 assert.equal(await f('#matrix button').count(),9)
 await page.goto(base+'?scene=feasibility&sku=p062&strategy=revised')
 await f('.start:enabled').waitFor()
 assert.equal(await f('.plan option').count(),1)
 assert.equal(await f('.plan').inputValue(),'fixed')
 assert.equal(await f('.panes canvas').count(),3)
 assert.equal(await f('.notice').innerText(),'')
 await f('.wire').click()
 await f('.scrub').fill('31')
 assert.equal(await f('.scrub').inputValue(),'31')
 await page.setViewportSize({width:390,height:840})
 assert.ok(await f('body').evaluate(body=>body.scrollWidth<=body.clientWidth))
 assert.deepEqual(errors,[])
 console.log(items.length+' SKUs verified across catalog and trial menus. P062 uses stock hands.')
}finally{await browser.close()}
