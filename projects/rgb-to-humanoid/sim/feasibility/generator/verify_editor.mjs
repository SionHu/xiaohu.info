import {chromium} from 'playwright'
import assert from 'node:assert/strict'
const base=process.argv[2]+'/projects/rgb-to-humanoid/'
const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
try{
 const page=await browser.newPage({viewport:{width:1300,height:930}})
 const errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 page.on('console',e=>{if(e.type()==='error'&&!e.text().includes('favicon'))console.log(e.text().slice(0,200))})
 const f=s=>page.frameLocator('#simulator').locator(s)
 for(const id of process.argv.length>3?process.argv.slice(3):['p123','p062','p010','p046','beef-profile']){
  if(id==='p062'){
   await page.goto(base+'?scene=retail&sku=p062&mode=editor')
   await f('.start:enabled').waitFor()
   assert.equal(await f('.plan').inputValue(),'fixed')
   continue
  }
  await page.goto(base+'?scene=retail&mode=editor&sku='+id)
  await f('#grid button').first().waitFor({timeout:15000})
  assert.equal(await f('#sku').inputValue(),id)
  assert.equal(await f('#sites button').count(),3)
  assert.equal(await f('#hands button').count(),3)
  assert.equal(await f('#grid button').count(),9)
  if(process.env.CAPTURE)await f('main').screenshot({path:'/tmp/annotate-'+id+'.jpg'})
  await f('#preview').click()
  for(const [i,name] of ['Dex1','Dex3','BrainCo'].entries()){
   await f('#hands button').nth(i).click()
   await f('#hint').filter({hasText:name+' · μ'}).waitFor({timeout:16000})
   if(process.env.CAPTURE&&i===1)await f('section').screenshot({path:'/tmp/hand-'+id+'.jpg'})
  }
  await f('#place').click()
  await f('canvas').click()
  await f('#draft').waitFor()
  assert.ok(await f('#results').isHidden())
  assert.ok(await f('#preview').isDisabled())
  await page.reload()
  await f('#draft').waitFor()
  await f('#reset').click()
  await f('#results').waitFor()
  if(id==='beef-profile'){
   page.once('dialog',d=>d.accept('Custom wall'))
   await f('#add').click()
   await f('#z').fill('21')
   await f('#z').press('Tab')
   const downloaded=page.waitForEvent('download')
   await f('#download').click()
   const fs=await import('node:fs/promises')
   const data=JSON.parse(await fs.readFile(await (await downloaded).path(),'utf8'))
   assert.deepEqual(data[id].at(-1),{name:'Custom wall',x:0,z:21,side:0})
   if(process.env.CUSTOM_TRIAL){
    await f('#file').setInputFiles(process.env.CUSTOM_TRIAL)
    await f('#status').filter({hasText:'Local results'}).waitFor()
    assert.ok(await f('#preview').isDisabled())
   }
   await f('#remove').click()
   await f('#overview').click()
   await f('#totals tr').last().waitFor()
   assert.equal(await f('#totals tr').count(),16)
   await f('#close').click()
  }
  console.log(id,'verified')
 }
 await page.setViewportSize({width:375,height:820})
 assert.ok(await f('body').evaluate(b=>b.scrollWidth<=b.clientWidth))
 assert.deepEqual(errors,[])
}finally{await browser.close()}
