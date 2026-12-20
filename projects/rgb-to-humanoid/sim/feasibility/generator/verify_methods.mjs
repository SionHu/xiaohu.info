import {chromium} from 'playwright'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
try{
 const base=process.argv[2]+'/projects/rgb-to-humanoid/'
 const page=await browser.newPage({viewport:{width:1350,height:960}})
 const errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 page.on('response',r=>{if(!r.ok()&&r.status()!==304&&r.url().includes('/strategies/'))errors.push(r.url())})
 const f=s=>page.frameLocator('#simulator').locator(s)
 for(const sku of ['p123','p062','beef-profile','p010','p046']){
  if(sku==='p062'){
   await page.goto(base+'?scene=retail&sku=p062&mode=editor')
   await f('.start:enabled').waitFor()
   assert.equal(await f('.plan').inputValue(),'fixed')
   continue
  }
  await page.goto(base+'?scene=retail&mode=editor&method=huro&hand=brainco&site=1&sku='+sku)
  await f('#run:enabled').waitFor()
  assert.equal(await f('#methods button[aria-pressed=true]').innerText(),'HuRo + IK')
  assert.equal(await f('#matrix button').count(),15)
  for(const [i,m] of ['fixed','contact','huro','directional','orientation'].entries()){
   await f('#matrix button').nth(3*i+2).click()
   const path=(i?'strategies/'+sku+'-'+m:'primitives/'+sku)+'.json'
   const data=await (await page.request.get(base+'sim/feasibility/'+path)).json()
   const block=data.cases.filter(c=>c.hand==='brainco'&&c.site===data.sites[1].name)
   const expected=block.filter(c=>['placed','stack'].includes(c.decision)).length+' · '+block.filter(c=>c.reason).length
   assert.equal(await f('#matrix button[aria-pressed=true]').innerText(),expected)
   assert.ok((await f('#data').getAttribute('href')).includes(path))
   if(m==='orientation'){
    assert.equal(await f('#angleRows tr').count(),7)
    assert.equal(await f('#angleRows tr.selected').count(),1)
    assert.match(await f('#poseDelta').textContent(),/Wrist/)
   }
   if(m==='directional'){
    assert.equal(await f('#probeRows tr').count(),6)
    assert.equal(await f('#probeRows tr.selected').count(),1)
   }
   if(!i)await f('#preview').click()
   const count=i?block[4].frame[2].length:null
   await f('#hint').filter({hasText:'Published · BrainCo · μ 0.35'}).waitFor()
   if(i)assert.ok((await f('#hint').innerText()).includes(count+' contacts'))
  }
  if(process.env.CAPTURE)await f('main').screenshot({path:'/tmp/strategy-'+sku+'.jpg'})
  console.log('Matched five published strategies for',sku)
 }
 await f('#overview').click()
 await f('#totals tr').first().waitFor()
 assert.equal(await f('#totals tr').count(),16)
 for(const v of ['review','hold','pass'])await f('#overviewMode').selectOption(v)
 await f('#close').click()
 await f('#z').fill('146');await f('#z').press('Tab')
 await f('#draft').waitFor()
 for(const method of ['huro','contact','directional','orientation']){
  await f('#methods button').nth(method==='orientation'?4:method==='directional'?3:method==='huro'?2:1).click()
  await f('#run').click()
  await f('#progress').waitFor({state:'hidden',timeout:120000})
  assert.match(await f('#activity').innerText(),/54 rollouts/)
  const saved=page.waitForEvent('download')
  await f('#data').click()
  const report=JSON.parse(await fs.readFile(await (await saved).path(),'utf8'))
  assert.equal(report.method,method)
  if(method==='orientation'){
   for(const plan of Object.values(report.plans)){
    assert.equal(plan.orientations.length,7)
    assert.equal(plan.probes.length,6)
    assert.deepEqual(plan.angle,plan.orientations.reduce((a,b)=>a.score>=b.score?a:b).angle)
   }
  }
  if(method==='directional'){
   for(const plan of Object.values(report.plans)){
    assert.equal(plan.probes.length,6)
    assert.equal(new Set(plan.probes.map(p=>p.direction)).size,3)
    assert.equal(plan.screen.score,Math.max(...plan.probes.map(p=>p.screen.score)))
   }
  }
  assert.equal(report.sites[0].z,146)
  assert.equal(Object.keys(report.plans).length,3)
  assert.equal(report.cases.length,27)
  await f('#preview').click()
  await f('#hint').filter({hasText:'Browser · BrainCo'}).waitFor()
  console.log(method,await f('#hands').innerText())
 }
 await page.reload()
 await f('#live').waitFor()
 assert.equal(await f('#matrix button:enabled').count(),12)
 await f('#matrix button').nth(8).click()
 assert.equal(await f('#methods button[aria-pressed=true]').innerText(),'HuRo + IK')
 await page.setViewportSize({width:390,height:844})
 assert.ok(await f('body').evaluate(b=>b.scrollWidth<=b.clientWidth))
 assert.deepEqual(errors,[])
}finally{await browser.close()}
await import('./verify_directions.mjs')
