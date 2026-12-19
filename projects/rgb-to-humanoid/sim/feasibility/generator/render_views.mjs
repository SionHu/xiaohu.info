// Render the shipped catalog meshes and textures without studio light or perspective.
import {chromium} from 'playwright'
import fs from 'node:fs/promises'
const [base,out]=process.argv.slice(2)
const browser=await chromium.launch({channel:'chrome',args:['--enable-unsafe-swiftshader']})
try{
 const p=await browser.newPage()
 const prefix=base+'/projects/rgb-to-humanoid/sim/feasibility/'
 await p.goto(prefix+'catalog.html?collection=retail&sku=p123&audit=1')
 const inv=await (await p.request.get(prefix+'inventory.json')).json()
 for(const {id,views} of inv.items){
  await p.locator('#picker').selectOption(id,{force:true})
  await p.waitForFunction(id=>window.catalogForAudit?.id===id,id)
  const {size,frames}=await p.evaluate(async faces=>{
   const T=await import('three')
   const m=window.catalogForAudit.model.clone(true)
   m.position.set(0,0,0)
   const textures=[]
   m.traverse(c=>{
    if(!c.isMesh)return
    function plain(mat){
     if(mat.map)textures.push(mat.map)
     return new T.MeshBasicMaterial({map:mat.map,color:mat.color,side:T.DoubleSide})
    }
    c.material=Array.isArray(c.material)?c.material.map(plain):plain(c.material)
   })
   for(let k=0;k<100&&textures.some(t=>!t.image?.width);k++)await new Promise(r=>setTimeout(r,100))
   if(!textures.length||textures.some(t=>!t.image?.width))throw Error('Missing texture')
   const bounds=new T.Box3().setFromObject(m,true),dims=bounds.getSize(new T.Vector3())
   m.position.sub(bounds.getCenter(new T.Vector3()))
   const size=[dims.x,dims.z,dims.y].map(v=>v*1000)
   const scene=new T.Scene();scene.add(m)
   const r=new T.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true})
   r.setSize(512,512)
   const s=Math.max(...dims.toArray())*.54,cam=new T.OrthographicCamera(-s,s,s,-s,.01,3)
   const frames={}
   const dirs={front:window.catalogForAudit.id==='beef-profile'?[0,.21,1]:[0,0,1],back:[0,0,-1],left:[-1,0,0],right:[1,0,0],top:[0,1,0],bottom:[0,-1,0]}
   for(const face of faces){
    if(!(face in dirs))continue
    cam.position.set(...dirs[face])
    if(['top','bottom'].includes(face))cam.up.set(0,0,face==='top'?-1:1)
    else cam.up.set(0,1,0)
    cam.lookAt(0,0,0);r.render(scene,cam)
    frames[face]=r.domElement.toDataURL().split(',')[1]
   }
   r.dispose();r.forceContextLoss()
   return {size,frames}
  },[...new Set([...Object.keys(views),'right'])])
  await fs.writeFile(out+'/'+id+'.json',JSON.stringify(size))
  for(const [face,data] of Object.entries(frames))await fs.writeFile(out+'/'+id+'-'+face+'.png',Buffer.from(data,'base64'))
 }
}finally{await browser.close()}
