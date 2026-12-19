import * as T from 'three'
// Rounded pouch with a broad folded base, inset side gussets and a pinched heat seal.
// Displacements come from the original 5 x 3 x 6 FEM grid throughout the replay.
export function dogMesh(){
 const group=new T.Group(),parts=[]
 const levels=[[0,.091,.038,.279],[.025,.094,.051,.281],[.09,.098,.055,.295],[.22,.100,.058,.298],[.52,.101,.055,.299],[.65,.096,.047,.282],[.86,.094,.029,.276],[.96,.093,.005,.273],[.98,.093,.002,.272],[1,.093,.001,.272]]
 for(const sign of [-1,1]){
  const positions=[],uv=[],index=[],weights=[]
  for(let j=0;j<=92;j++){
   const t=j/92,k=levels.findIndex((r,i)=>i&&r[0]>=t)
   const a=levels[k-1],b=levels[k]
   const [,w,d,half]=a.map((v,i)=>T.MathUtils.lerp(v,b[i],(t-a[0])/(b[0]-a[0])))
   for(let i=0;i<=60;i++){
    const u=2*i/60-1,v=Math.abs(u),fold=Math.exp(-Math.pow((v-.89)/.042,2))
    const seam=1-.22*fold*(1-t)
    const bulge=Math.pow(1-v**5,.36)*seam
    const ripple=(.00085*Math.sin(32*u+7*t)+.0006*Math.sin(77*t+10*u))*v*v+.002*Math.sin(36*u)*Math.exp(-Math.pow((t-.085)/.077,2))
    const y=sign*(bulge*(d+ripple*Math.min(1,(1-t)*15)))
    const z=.318*t+.004*Math.exp(-t*33)*(1-u*u)
    positions.push(u*w,y,z)
    uv.push(.5-sign*half*u,.041+.918*t)
    if(j&&i){const n=j*61+i;index.push(n-62,n-61,n,n-62,n,n-1)}
    const X=2+2*u,Z=t*5,I=Math.min(3,Math.floor(X)),K=Math.min(4,Math.floor(Z))
    const links=[]
    for(const r of [0,1])for(const l of [0,1])for(const q of [0,1]){
     links.push([(I+r)*18+(1+l*sign)*6+K+q,(r?X-I:1-X+I)*(q?Z-K:1-Z+K)*(l?bulge:1-bulge)])
    }
    weights.push(links)
   }
  }
  // Close the underside and top edge at the centerline.
  for(const j of [0,92]){
   for(let i=0;i<=60;i++){
    const n=j*61+i,r=positions.length/3
    positions.push(positions[3*n],0,positions[3*n+2]);uv.push(uv[2*n],uv[2*n+1])
    weights.push(weights[n].map(([idx,w])=>[idx-6*(Math.floor(idx/6)%3-1),w]))
    if(i)index.push(n-1,n,r,r,r-1,n-1)
   }
  }
  const geo=new T.BufferGeometry(),pos=new T.Float32BufferAttribute(positions,3)
  geo.setAttribute('position',pos);geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2));geo.setIndex(index);geo.computeVertexNormals()
  const map=new T.TextureLoader().load('p123/'+(sign<0?'label':'back')+'.jpg',()=>group.userData.repaint?.())
  map.colorSpace=T.SRGBColorSpace;map.anisotropy=8
  const mat=new T.MeshStandardMaterial({map,side:T.DoubleSide,roughness:.58})
  const part=new T.Mesh(geo,mat);part.castShadow=part.receiveShadow=true
  group.add(part);parts.push({pos,positions,weights,geo})
 }
 const rest=Array.from({length:90},(_,i)=>{
  const u=(Math.floor(i/18)-2)/2,k=i%6
  return [u*[.094,.098,.098,.096,.094,.090][k],(Math.floor(i/6)%3-1)*[.050,.054,.053,.049,.034,.010][k]*(1-.30*u*u),.004+.062*k]
 })
 group.userData.update=points=>{
  const delta=points.map((p,i)=>p.map((v,j)=>v-rest[i][j]))
  for(const {pos,positions,weights,geo} of parts){
   pos.array.set(positions)
   weights.forEach((list,i)=>{for(const [idx,w] of list)for(let j=0;j<3;j++)pos.array[3*i+j]+=w*delta[idx][j]})
   pos.needsUpdate=true;geo.computeVertexNormals();geo.computeBoundingSphere()
  }
 }
 return group
}
