import {chromium} from 'playwright'
import assert from 'node:assert/strict'
const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
try {
 const base=process.argv[2]+'/projects/rgb-to-humanoid/'
 const url=base+'?scene=retail&mode=canonical&sku=p123&phase=stationary&hand=brainco&strategy=feedback&trial=4'
 const page=await browser.newPage({viewport:{width:1350,height:960}})
 const errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 page.on('response',r=>{if(r.status()>=400&&r.url().includes('/sim/'))errors.push(r.url())})
 const f=s=>page.frameLocator('#simulator').locator(s)
 await page.goto(url)
 await f('#play:enabled').waitFor()
 const data=await (await page.request.get(base+'sim/feasibility/canonical/strain/stationary/results.json?v=46')).json()
 assert.equal(await f('#hand').inputValue(),'brainco')
 assert.equal(await f('#grid button').count(),9)
 assert.equal(await f('#compare button').count(),12)
 await page.screenshot({path:'/tmp/grasp45.jpg'})
 const buttons=f('#compare button')
 for(const [i,a] of data.rows.entries()){
  assert.equal(await buttons.nth(i).innerText(),a.cases.slice(0,9).filter(c=>c.passed).length+'/9')
  await buttons.nth(i).click()
  await f('#play:enabled').waitFor()
  assert.equal(await f('#hand').inputValue(),a.hand)
  assert.equal((await f('#audit').innerText()).includes('Grip updates'),a.method==='velocity')
  assert.equal(await f('#grid button').evaluateAll(bs=>bs.map(b=>b.className==='held').join()),a.cases.slice(0,9).map(c=>c.passed).join())
  assert.equal((await f('#trigger').innerText()).includes('Trigger'),!!a.control)
 }
 await f('#grid button').first().click()
 await f('#play:enabled').waitFor()
 await page.waitForURL(u=>u.searchParams.get('trial')==='0')
 await f('#play').click()
 await f('#time').filter({hasText:'2.10 s'}).waitFor()
 await f('#about').click()
 await f('#method[open]').waitFor()
 await f('#close').click()
 await page.setViewportSize({width:390,height:844})
 assert.ok(await f('body').evaluate(b=>b.scrollWidth<=b.clientWidth))
 await page.screenshot({path:'/tmp/grasp45-mobile.jpg'})
 await f('#phase').selectOption('grasp')
 await f('#pins button').last().waitFor()
 await f('#phase').selectOption('stationary')
 await f('#play:enabled').waitFor()
 await page.goto(base+'sim/feasibility/p123-research.html')
 await page.locator('#outcomes tr').nth(2).waitFor()
 assert.deepEqual(errors,[])
 console.log('P123 replay, results, deep links, mobile layout and research page passed')
} finally {await browser.close()}
