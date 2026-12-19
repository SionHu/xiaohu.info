import * as T from 'three'

// Render the actual outside triangles. Contact also extends by MuJoCo's 4 mm flex radius.
export function flexSurface(model,heat=false){
 const {boundary,points,layers}=model
 const group=new T.Group(),parts=[]
 const row=i=>Math.floor(i/layers)%3
 for(const sign of [-1,1]){
  const triangles=boundary.filter(face=>(face.reduce((s,i)=>s+row(i),0)<3?-1:1)===sign)
  const ids=triangles.flat(),uv=[]
  for(const i of ids){
   const [x,,z]=points[i],k=i%layers
   const edge=points[12*layers+k][0],t=(z-.004)/.3372
   const half=t<.2?.304-.21*t:t>.8?.262+.21*(t-.8):.262
   uv.push(.5-sign*x/edge*half,.012+.976*t)
  }
  const geo=new T.BufferGeometry()
  const pos=new T.Float32BufferAttribute(new Float32Array(ids.length*3),3)
  geo.setAttribute('position',pos);geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2))
  const mat=new T.MeshStandardMaterial({side:T.DoubleSide,roughness:.5})
  if(!heat){
   mat.map=new T.TextureLoader().load('p062/'+(sign<0?'label':'back')+'.jpg',()=>group.userData.repaint?.())
   mat.map.colorSpace=T.SRGBColorSpace
  }
  const mesh=new T.Mesh(geo,mat)
  mesh.castShadow=mesh.receiveShadow=true;group.add(mesh);parts.push({ids,pos,geo})
 }
 group.userData.update=vertices=>{
  if(vertices.length!==points.length)throw Error('Flex replay topology mismatch')
  for(const {ids,pos,geo} of parts){
   ids.forEach((i,j)=>pos.setXYZ(j,...vertices[i]))
   pos.needsUpdate=true;geo.computeVertexNormals();geo.computeBoundingSphere()
  }
 }
 group.userData.update(points)
 return group
}
