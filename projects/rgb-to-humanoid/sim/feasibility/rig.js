import {bagMesh} from './bags.js?v=34'
import {STLLoader} from '../STLLoader.js'
import {GLTFLoader} from '../objects/GLTFLoader.js'
const sources=new Map()
import * as T from 'three'
import {OrbitControls} from '../OrbitControls.js'
const cache=new Map()
async function read(path){if(!cache.has(path))cache.set(path,fetch(path+(path.includes('?')?'&':'?')+'rig=38').then(r=>{if(!r.ok)throw Error('Could not load '+path);return r.json()}));return cache.get(path)}
const stls=new Map(),loader=new STLLoader()
async function visuals(key){
 const links=(await read('visual-links.json'))[key]
 return Promise.all(links.map(async link=>{
  const file=link.file
  if(!stls.has(file))stls.set(file,loader.loadAsync('../meshes/'+file).catch(error=>{stls.delete(file);throw error}))
  return {...link,geo:await stls.get(file)}
 }))
}

export {read,visuals,sources}
export async function loadSKU(data){
 if(!['profile','tray'].includes(data.geometry)||sources.has(data.id))return
 const file=data.geometry==='tray'?'tray.glb':'can.glb?v=2'
 sources.set(data.id,(await new GLTFLoader().loadAsync(data.id+'/'+file)).scene)
}
export function createRig(ui,canvas){
 let models=[],region,bag,padMeshes=[]
 const scene=new T.Scene(),camera=new T.PerspectiveCamera(38,1,.002,4),renderer=new T.WebGLRenderer({canvas:canvas,antialias:true})
renderer.setPixelRatio(Math.min(2,devicePixelRatio))
scene.background=new T.Color(0xf0f1f2)
camera.up.set(0,0,1)
const orbit=new OrbitControls(camera,renderer.domElement)
orbit.minDistance=.16;orbit.maxDistance=1.3
const reset=()=>{orbit.target.set(...(ui.bag?[.115,0,.255]:[.107,0,.089]));camera.position.set(...(ui.bag?[.37,-.99,.49]:[.18,-.56,.36]));orbit.update()}
reset()
new ResizeObserver(()=>{const {clientWidth:w,clientHeight:h}=ui.stage;if(!w||!h)return;renderer.setSize(w,h,false);camera.aspect=w/h;camera.fov=ui.compact?Math.max(36,Math.min(70,44*h/w)):38;camera.updateProjectionMatrix();render()}).observe(ui.stage)
scene.add(new T.HemisphereLight(0xffffff,0xb9c4db,1.9))
const light=new T.DirectionalLight(0xfff5df,2.2); light.position.set(-.2,-.35,.8);scene.add(light)
renderer.shadowMap.enabled=true;light.castShadow=true;Object.assign(light.shadow.camera,{left:-.48,right:.48,top:.48,bottom:-.48,near:.01,far:2});light.shadow.camera.updateProjectionMatrix();render();light.shadow.mapSize.set(1024,1024);light.shadow.bias=-.0003
function mesh(parent,geo,color){const m=new T.Mesh(geo,new T.MeshStandardMaterial({color,side:T.DoubleSide}));m.castShadow=m.receiveShadow=true;parent.add(m);return m}
const deck=mesh(scene,new T.BoxGeometry(.8,.5,.024),0xd6dbde);deck.position.set(.09,0,-.012)
const grid=new T.GridHelper(.5,20,0x9baab9,0xa8b7c7);grid.rotation.x=Math.PI/2;grid.position.set(.09,0,.0001);scene.add(grid)
const dots=Array.from({length:40},()=>{const m=new T.Mesh(new T.SphereGeometry(.0025),new T.MeshBasicMaterial({color:0x00ec91,depthTest:false}));m.renderOrder=9;m.visible=false;scene.add(m);return m})
function geometry(data,hulls,num,cacheMask,links){
 for(const g of models){scene.remove(g);g.traverse(o=>{if(o.userData.profile)return;if(!o.userData.link)o.geometry?.dispose();o.material?.dispose()})}
 models=Array.from({length:num},()=>new T.Group());scene.add(...models)
 for(const {index,file,pose,geo,pieces} of links){
  if(index>=num-2||hulls.filter(h=>h[0]===index).length<pieces)throw Error('Model and trial version mismatch')
  const dark=/base|wrist|_tip|distal|palm/i.test(file)
  const link=mesh(models[index],geo,dark?0x39485d:0xd7e0eb)
  link.userData.link=true;link.name=file;link.material.roughness=.45;link.material.metalness=.23
  link.applyMatrix4(new T.Matrix4().set(...pose.flat()))
 }
 if(hulls.length!==links.reduce((sum,l)=>sum+l.pieces,0))throw Error('Collision data version mismatch')
 for(const [i,p,f] of hulls){
  const geo=new T.BufferGeometry();geo.setAttribute('position',new T.Float32BufferAttribute(p.flat(),3));geo.setIndex(f)
  const flat=geo.toNonIndexed();flat.computeVertexNormals();geo.dispose()
  const part=new T.LineSegments(new T.EdgesGeometry(flat,6),new T.LineBasicMaterial({color:0xe5610c,depthTest:false,transparent:true,opacity:.68}))
  flat.dispose();part.renderOrder=5;part.visible=ui.wire.checked;models[i].add(part)
 }
 if(ui.bag){
  if(data.tool){
   const {links:count,pads}=data.tool
   if(count!==num-2)throw Error('Hand topology mismatch')
   if(data.id==='p123'){
    for(let i=0;i<count;i++){
     const left=models[i].clone()
     left.scale.x=-1
     scene.add(left);models.splice(models.length-2,0,left)
    }
   }else{
    padMeshes=pads.map(size=>{
     const pad=mesh(scene,new T.BoxGeometry(...size),0x168b91)
     pad.add(new T.LineSegments(new T.EdgesGeometry(pad.geometry),new T.LineBasicMaterial({color:0x063d43})))
     return pad
    })
   }
  }
  if(!bag){
   const target=mesh(scene,new T.BoxGeometry(.215,.14,.0005),0x7eaa9b)
   target.position.set(.24,0,.0004);target.receiveShadow=true
  }else scene.remove(bag)
  bag=data.surface??bagMesh(data.id);bag.userData.repaint=render;scene.add(bag)
  return
 }
 const r=(data.width_mm||data.diameter_mm)/2000,h=data.height_mm/1000
 for(const g of models.slice(-2)){
  function cyl(rad,height,color,z=0){const v=mesh(g,new T.CylinderGeometry(rad,rad,height,72),color);v.rotation.x=Math.PI/2;v.position.z=z;return v}
  if(data.geometry==='profile'||data.geometry==='tray'){
   const obj=sources.get(data.id).clone();obj.rotation.x=Math.PI/2
   obj.traverse(o=>{o.userData.profile=true;o.castShadow=o.receiveShadow=true})
   g.add(obj)
  }else {cyl(r,h,0xc59141);cyl(r+.00004,h*.86,0xb53032);cyl(r+.00008,h*.45,0xffefd2)}
  if(g===models.at(-1)&&data.geometry==='tray'){
   const geo=new T.BufferGeometry()
   geo.setAttribute('position',new T.Float32BufferAttribute(cacheMask.samples.flatMap(([x,y,z])=>[x*1.012,y,z]),3))
   region=new T.Points(geo,new T.PointsMaterial({color:0x00dba1,size:4,sizeAttenuation:false}))
   region.visible=ui.mask.checked;g.add(region)
  }else if(g===models.at(-1)){region=cyl((data.wall_mm||data.diameter_mm)/2000+.0003,h*data.mask.heightFraction,0x00dba1);region.visible=ui.mask.checked}
 }
}
const wire=()=>{if(bag?.userData.wire)bag.userData.wire(ui.wire.checked);else if(bag&&ui.flexWire)bag.children.forEach(o=>o.material.wireframe=ui.wire.checked);models.slice(0,-2).forEach(g=>g.children.forEach(o=>{if(o.isLineSegments)o.visible=ui.wire.checked}))}
const mask=()=>{if(region)region.visible=ui.mask.checked}

 function pose([poses,points,contacts,,shoes=[]]){
 if(bag){
  models.forEach((g,i)=>g.visible=i<poses.length)
  padMeshes.forEach((pad,i)=>{
   pad.visible=!!shoes[i]
   if(!pad.visible)return
   const [x,y,z,w,a,b,c]=shoes[i]
   pad.position.set(x,y,z);pad.quaternion.set(a,b,c,w).normalize()
  })
 }
 if(bag){bag.userData.update(points);points=contacts}
 poses.forEach(([x,y,z,w,a,b,c],k)=>{models[k].position.set(x,y,z);models[k].quaternion.set(a,b,c,w).normalize()})
 dots.forEach((m,j)=>{m.visible=!!points[j];if(m.visible)m.position.set(...points[j])})

 }
 function render(){renderer.render(scene,camera)}
 return {geometry,pose,wire,mask,reset,render,orbit,camera,renderer}
}
