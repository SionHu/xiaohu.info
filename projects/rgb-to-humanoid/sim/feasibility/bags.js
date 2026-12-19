import {dogMesh} from './dog.js'
import {packageMesh} from './packages.js?v=34'
import * as T from 'three'
export const bags={
 p123:{name:'P123 · Supreme Source Chicken',mass:2268,dimensions:'204 × 116 × 318 mm',young:30,color:0x275341,product:'https://www.amazon.com/dp/B0F7BVYC7N',video:'https://www.youtube.com/watch?v=_ryycjlQ6cU&t=2197s',time:'36:37',note:'The worker supports a red Supreme Source bag with two hands. The chicken listing supplies the green front and 5 lb net weight. Envelope estimated from proportions. Package weight excluded.'},
 p062:{name:'P062 · Lay’s Classic',mass:231.33,dimensions:'192 × 78 × 345 mm',young:4.5,color:0xf8be20,product:'https://www.target.com/p/-/A-47085532',video:'https://www.youtube.com/shorts/GQEb1YL2xhk?t=11',time:'0:11',note:'The worker fronts Chips Oman behind a rail. The Lay’s 8 oz listing supplies dimensions and a 0.51 lb package weight. The test has no rail.'}
}
export function bagMesh(id,raw=false){
 if(id==='p123'&&!raw)return dogMesh()
 if(id==='p062'&&!raw)return packageMesh(id)
 const group=new T.Group(),texture=new T.TextureLoader().load(id+'/front.jpg',()=>group.userData.repaint?.())
 texture.colorSpace=T.SRGBColorSpace
 const parts=[]
 // Same 5 × 3 × 6 vertex indexing and face diagonals as the tetrahedral grid.
 for(const [axis,fixed,a,b] of [[1,0,0,2],[1,2,0,2],[0,0,1,2],[0,4,1,2],[2,0,0,1],[2,5,0,1]]){
  const dim=[5,3,6],ids=[],uv=[],index=[],front=axis===1&&fixed===0
  for(let i=0;i<dim[a];i++)for(let j=0;j<dim[b];j++){
   const v=[];v[axis]=fixed;v[a]=i;v[b]=j
   const k=ids.length,stride=dim[b]
   ids.push(v[0]*18+v[1]*6+v[2])
   const inset=id==='p062'?[.03,.09,.09,.09,.09,.03][j]:[.03,.02,.01,.01,.03,.035][j]
   uv.push(front?inset+(1-2*inset)*i/4:i/(dim[a]-1),j/(dim[b]-1))
   if(i&&j)index.push(k-stride-1,k-1,k,k-stride-1,k,k-stride)
  }
  const g=new T.BufferGeometry(),p=new T.Float32BufferAttribute(new Float32Array(ids.length*3),3)
  g.setAttribute('position',p);g.setAttribute('uv',new T.Float32BufferAttribute(uv,2));g.setIndex(index)
  const m=new T.Mesh(g,new T.MeshStandardMaterial({side:T.DoubleSide,roughness:.58,map:front?texture:null,color:front?0xffffff:bags[id].color}))
  m.castShadow=m.receiveShadow=true;group.add(m);parts.push({ids,p,g})
 }
 group.userData.update=vertices=>{
  for(const {ids,p,g} of parts){
   ids.forEach((n,i)=>p.setXYZ(i,...vertices[n]));p.needsUpdate=true;g.computeVertexNormals();g.computeBoundingSphere()
  }
 }
 return group
}
