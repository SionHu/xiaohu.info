import {chromium} from 'playwright'
import assert from 'node:assert/strict'
const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
try{
 const base=process.argv[2]+'/projects/rgb-to-humanoid/'
 const page=await browser.newPage({viewport:{width:1350,height:960}})
 const errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 page.on('response',r=>{if(r.status()>=400&&r.url().includes('/sim/'))errors.push(r.url())})
 const f=s=>page.frameLocator('#simulator').locator(s)
 for(const sku of (process.argv.length>3?process.argv.slice(3):['p123','p062','beef-profile','p010','p046'])){
  if(sku==='p062'){
   await page.goto(base+'?scene=retail&sku=p062&mode=canonical')
   await f('.start:enabled').waitFor()
   assert.equal(await f('.plan').inputValue(),'fixed')
   continue
  }
  await page.goto(base+'?scene=retail&mode=canonical&phase=grasp&sku='+sku)
  await f('#pins button').last().waitFor()
  assert.equal(await f('#pins button').count(),10)
  assert.equal(await f('#conditions button').count(),9)
  const bag=['p062','p123'].includes(sku)
  const report=await (await page.request.get(base+'sim/feasibility/canonical/'+(bag?'strain/':'')+sku+'.json?v=44')).json()
  if(sku==='p123'){
   assert.equal(await f('#phase').inputValue(),'grasp')
   const scores=await (await page.request.get(base+'sim/feasibility/canonical/strain/p123-new-scores.json?v=44')).json()
   report.rows.forEach((r,i)=>r.cases.forEach((a,j)=>a.decision=scores.grid[i*9+j][0]))
  }
  if(bag){
   assert.equal(await f('#material').inputValue(),'strain')
   await f('#checks').click()
   await f('#validation[open]').waitFor()
   assert.equal(await f('#counts span').count(),24)
   assert.equal(await f('#press span').count(),12)
   await page.screenshot({path:'/tmp/'+sku+'-checks44.jpg'})
   await f('#dismissChecks').click()
  }
  for(const hand of ['dex1','dex3','brainco']){
   await f('#hand').selectOption(hand)
   const expected=report.rows.filter(r=>r.hand===hand).map(r=>{
    const clear=r.cases.filter(c=>c.decision!=='obstructed')
    return clear.length?clear.filter(c=>['placed','stack','held'].includes(c.decision)).length+'/'+clear.length:'×'
   })
   assert.equal(expected.length,50)
   assert.deepEqual(await f('#matrix button:not(.label)').allTextContents(),expected)
   await f('#pins button').first().click()
   await f('#matrix button:not(.label)').nth(2).click()
   await f('#grip').click()
   await f('#hint').filter({hasText:/Closure|Obstructed/}).waitFor()
   await f('#matrix button:not(.label)').last().click()
   await f('#hint').filter({hasText:/Closure|Obstructed/}).waitFor()
   await page.waitForURL(url=>url.searchParams.get("direction")==="Bottom"&&url.searchParams.get("twist")==="90")
   assert.equal(new URL(page.url()).searchParams.get('direction'),'Bottom')
   assert.equal(new URL(page.url()).searchParams.get('twist'),'90')
   await f('#sphere').click()
  }
  await f('#cross button').first().click()
  await f('#conditions button').first().click()
  assert.match(await f('#detail').innerText(),/0.15/)
  await f('#matrix button:not(.label)').nth(2).click()
  if(sku!=='beef-profile'){
   await f('#compareFit').click()
   await f('#fitRows button').last().click()
   if(['p010','p046'].includes(sku)){
    assert.equal(await f('#fitCases span').count(),40)
    await f('#fingerStudy').click()
    await f('#fitCases span').nth(30).waitFor({state:'detached'})
   }
   await f('#fitCases span').nth(29).waitFor()
   await f('#fitRows button').last().click()
   assert.equal(await f('#fitCases span').count(),30)
   await page.screenshot({path:'/tmp/'+sku+'43.jpg'})
   await f('#dismiss').click()
  }
  await page.screenshot({path:'/tmp/'+sku+'42.jpg'})
  if(bag){
   await f('#material').selectOption('original')
   await page.waitForURL(u=>u.searchParams.get('material')==='original')
   await f('#pins button').last().waitFor()
   assert.equal(await f('#material').inputValue(),'original')
   await f('#material').selectOption('strain')
   await page.waitForURL(u=>u.searchParams.get('material')==='strain')
   await f('#pins button').last().waitFor()
  }
  if(sku==='p123'){
   await f('#phase').selectOption('transfer')
   await page.waitForURL(u=>u.searchParams.get('phase')==='transfer')
   await f('#pins button').last().waitFor()
   assert.equal(await f('#measure').innerText(),'Full transfer')
  }
  console.log(sku,errors)
 }
 await page.setViewportSize({width:390,height:844})
 await page.waitForTimeout(500)
 assert.ok(await f('body').evaluate(b=>b.scrollWidth<=b.clientWidth))
 await page.screenshot({path:'/tmp/mobile42.jpg'})
 assert.deepEqual(errors,[])
}finally{await browser.close()}
await import('./verify_stationary.mjs')
await import('./verify_p118.mjs')
