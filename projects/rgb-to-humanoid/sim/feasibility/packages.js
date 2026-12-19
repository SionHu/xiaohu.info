import * as T from 'three'
export const references=[
 {id:'p010',name:'P010 · Quaker Lightly Salted Rice Cakes',group:'Packaged goods',dimensions:'143 × 130 × 298 mm',mass:'4.47 oz net · single bag',product:'https://www.amazon.com/dp/B0BRQSN1FZ',source:'https://www.target.com/p/-/A-13327690',video:'https://www.youtube.com/watch?v=Cw2JCone3Lk&t=485s',note:'Front and back from Target. The neck and rounded profile are estimates. Listed shipping dimensions include the loose wrapper.'},
 {id:'p046',name:'P046 · De Cecco Fusilli No. 34',group:'Packaged goods',dimensions:'132 × 79 × 183 mm',mass:'16 oz net',product:'https://www.amazon.com/dp/B0014CRZKG',source:'https://www.popshelf.com/p/de-cecco-pasta-fusilli-no-34-16-oz',video:'https://www.youtube.com/watch?v=JXsUFKxYDrs&t=987s',note:'Six Kroger views matched by UPC 024094070343. Box dimensions from pOpshelf. The window is photographic.'}
]
function material(group,path,crop){
 const map=new T.TextureLoader().load(path,()=>group.userData.repaint?.())
 map.colorSpace=T.SRGBColorSpace;map.anisotropy=8
 if(crop){map.offset.set(...crop);map.repeat.set(1-2*crop[0],1-2*crop[1])}
 return new T.MeshStandardMaterial({map,side:T.DoubleSide,roughness:.47})
}
export function packageMesh(id){
 const group=new T.Group()
 if(id==='p046'){
  const mats=['right','left','top','bottom','front','back'].map(face=>material(group,id+'/'+face+'.jpg',face==='front'?[.177,.022]:[.018,.013]))
  group.add(new T.Mesh(new T.BoxGeometry(.132,.183,.079),mats))
  return group
 }
 const chips=id==='p062',cols=60,rows=100,parts=[]
 // Closed rings with an elliptical cross-section and flattened crimped ends.
 // Match front and rear image silhouettes separately along each horizontal strip.
 for(const sign of [-1,1]){
  const geo=new T.BufferGeometry(),xyz=[],uv=[],indices=[],weights=[]
  for(let j=0;j<=rows;j++){
   const t=j/rows,end=Math.min(t,1-t)
   const profile=chips?[[0,.092,0,.312],[.039,.091,.001,.306],[.08,.088,.009,.296],[.22,.078,.029,.264],[.5,.079,.039,.263],[.78,.078,.031,.261],[.93,.09,.009,.298],[.96,.092,.001,.307],[1,.092,0,.31]]:
    [[0,.050,.048,.148],[.04,.048,.048,.146],[.67,.048,.048,.146],[.72,.043,.043,.131],[.785,.01,.01,.027],[.806,.008,.009,.023],[.92,.039,.017,.132],[1,.048,.021,.14]]
   const k=profile.findIndex((p,i)=>i&&p[0]>=t),a=profile[k-1],b=profile[k]
   const [_,w,d,half]=a.map((v,i)=>T.MathUtils.lerp(v,b[i],(t-a[0])/(b[0]-a[0])))
   for(let i=0;i<=cols;i++){
    const angle=Math.PI*(i/cols-.5),u=Math.sin(angle),v=Math.cos(angle)
    const wrinkle=.00125*Math.sin(23*u+8*t)*Math.sin(51*t+3*u)*(.12+u*u)+.00055*Math.sin(44*u+2*t)
    const x=w*u,y=sign*v*(d+wrinkle*Math.min(1,end*30)),z=(chips?.345:.298)*t
    xyz.push(x,y,z)
    uv.push(.5-sign*half*u,.012+.976*t)
    if(i&&j){
     const n=j*(cols+1)+i
     indices.push(n-cols-2,n-cols-1,n,n-cols-2,n,n-1)
    }
    if(chips){
     // Interpolate displacements from the recorded 5 x 3 x 6 flex nodes.
     const X=2+2*u,Z=t*5,I=Math.min(3,Math.floor(X)),K=Math.min(4,Math.floor(Z))
     const links=[]
     for(const r of [0,1])for(const l of [0,1])for(const q of [0,1]){
      const index=(I+r)*18+(1+l*sign)*6+K+q
      links.push([index,(r?X-I:1-X+I)*(q?Z-K:1-Z+K)*(l?v:1-v)])
     }
     weights.push(links)
    }
   }
  }
  const pos=new T.Float32BufferAttribute(xyz,3)
  geo.setAttribute('position',pos);geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2));geo.setIndex(indices)
  geo.computeVertexNormals()
  const mesh=new T.Mesh(geo,material(group,id+(sign<0?'/label.jpg':'/back.jpg')))
  group.add(mesh);parts.push({geo,pos,weights,xyz})
 }
 if(!chips){
  for(const [z,r,d,color] of [[0,.05,.048,0x1a4a7b],[.298,.048,.021,0xeeeef1]]){
   const cap=new T.Mesh(new T.CircleGeometry(r,60),new T.MeshStandardMaterial({color,side:T.DoubleSide}))
   cap.scale.y=d/r;cap.position.z=z;group.add(cap)
  }
 }
 if(chips){
  const ref=Array.from({length:90},(_,i)=>{
   const k=i%6,u=(Math.floor(i/18)-2)/2
   return [u*[.092,.077,.079,.079,.077,.092][k],(Math.floor(i/6)%3-1)*[.011,.031,.035,.035,.031,.009][k]*(1-.4*u*u),.004+.06744*k]
  })
  group.userData.update=points=>{
   const delta=points.map((p,i)=>p.map((v,j)=>v-ref[i][j]))
   for(const {geo,pos,weights,xyz} of parts){
    pos.array.set(xyz)
    weights.forEach((list,i)=>{
     for(const [index,w] of list)for(let j=0;j<3;j++)pos.array[3*i+j]+=w*delta[index][j]
    })
    pos.needsUpdate=true;geo.computeVertexNormals();geo.computeBoundingSphere()
   }
  }
 }
 return group
}
