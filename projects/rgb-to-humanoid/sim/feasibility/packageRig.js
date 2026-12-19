import * as T from 'three'
import {packageMesh} from './packages.js?v=34'
function shapeGeo({half:[x,y,z],type}){
 return type==='box'?new T.BoxGeometry(2*x,2*y,2*z):new T.CylinderGeometry(x,x,2*z,48).rotateX(Math.PI/2)
}
export function targetMesh({shapes}){
 const group=new T.Group()
 for(const shape of shapes){
  const geo=shapeGeo(shape).translate(...shape.center)
  group.add(new T.Mesh(geo))
 }
 return group
}
function setPose(g,[x,y,z,w,a,b,c]){
 g.position.set(x,y,z);g.quaternion.set(a,b,c,w).normalize()
}
export function replayMesh(id,{shapes}){
 const group=new T.Group(),root=new T.Group(),visual=packageMesh(id)
 visual.userData.repaint=()=>group.userData.repaint?.()
 group.add(root);root.add(visual)
 if(id==='p046'){
  visual.rotation.x=Math.PI/2;visual.position.z=.0915
 }
 // The rice wrapper binds above the tie to the second, passive body.
 const parts=[]
 if(id==='p010')for(const m of visual.children){
  const pos=m.geometry.attributes.position
  parts.push({m,pos,rest:pos.array.slice()})
 }
 const hulls=shapes.map(shape=>{
  const lines=new T.LineSegments(new T.EdgesGeometry(shapeGeo(shape)),new T.LineBasicMaterial({color:0x137991}))
  lines.position.set(...shape.center);if(shape.link)lines.position.z-=.220
  const frame=new T.Group();frame.visible=false;frame.add(lines);group.add(frame)
  return frame
 })
 group.userData.wire=checked=>{visual.visible=!checked;hulls.forEach(h=>h.visible=checked)}
 group.userData.update=poses=>{
  setPose(root,poses[0])
  hulls.forEach((h,i)=>setPose(h,poses[shapes[i].link]))
  if(!parts.length)return
  root.updateMatrix();const tie=hulls.at(-1);tie.updateMatrix()
  const matrix=root.matrix.clone().invert().multiply(tie.matrix).multiply(new T.Matrix4().makeTranslation(0,0,-.220))
  const a=new T.Vector3(),b=new T.Vector3()
  for(const {m,pos,rest} of parts){
   for(let j=0;j<pos.count;j++){
    a.fromArray(rest,3*j).add(m.position)
    const t=T.MathUtils.smoothstep(a.z,.210,.237)
    if(t>0)a.lerp(b.copy(a).applyMatrix4(matrix),t)
    a.sub(m.position);pos.setXYZ(j,a.x,a.y,a.z)
   }
   pos.needsUpdate=true;m.geometry.computeVertexNormals();m.geometry.computeBoundingSphere()
  }
 }
 return group
}
