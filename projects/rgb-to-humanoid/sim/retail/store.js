import * as T from 'three'
export function buildStore(scene,bodies,levels){
 const material=new Map()
 function mat(color){
  if(color.isMaterial)return color
  if(!material.has(color))material.set(color,new T.MeshStandardMaterial({color,roughness:.68}))
  return material.get(color)
 }
 function make(parent,geometry,color,x=0,y=0,z=0){
  const obj=new T.Mesh(geometry,Array.isArray(color)?color:mat(color))
  obj.position.set(x,y,z);obj.castShadow=obj.receiveShadow=true;parent.add(obj);return obj
 }
 const unit=new T.BoxGeometry(1,1,1)
 function box(p,x,y,z,l,w,h,color){const o=make(p,unit,color,x,y,z);o.scale.set(l,w,h);return o}
 function graphic(w,h,draw){
  const canvas=document.createElement('canvas');canvas.width=w;canvas.height=h
  draw(canvas.getContext('2d'),w,h)
  const map=new T.CanvasTexture(canvas);map.colorSpace=T.SRGBColorSpace;map.anisotropy=8
  return new T.MeshStandardMaterial({map,roughness:.68,side:T.DoubleSide})
 }
 function sign(p,x,y,z,w,h,m){
  const g=new T.PlaneGeometry(w,h).rotateX(Math.PI/2).rotateZ(-Math.PI/2)
  return make(p,g,m,x,y,z)
 }
 const cream=0xd8d2b6,edge=0xe9e4cf,steel=0x8a8d8b,gold=new T.MeshStandardMaterial({color:0xe5b756,metalness:.43,roughness:.36})
 const floor=graphic(1024,1024,(c,w,h)=>{
  for(let i=0;i<8;i++)for(let j=0;j<8;j++){
   c.fillStyle=(i*7+j*3)%5===1?'#ccb47b':'#ebe7d7';c.fillRect(i*128,j*128,128,128)
   c.strokeStyle='#bfb9a448';c.strokeRect(i*128,j*128,128,128)
  }
 })
 floor.map.wrapS=floor.map.wrapT=T.RepeatWrapping;floor.map.repeat.set(4,5)
 make(scene,new T.PlaneGeometry(9.6,12),floor).castShadow=false
 const colors=['#ad2429','#2266ac','#e98853','#45855d','#725593','#d7ab35','#d35090','#56a5bf']
 const labels=colors.map((color,k)=>graphic(768,160,c=>{
  for(let j=0;j<3;j++){
   c.save();c.translate(j*256,0);c.fillStyle=color;c.fillRect(0,0,256,160)
   c.fillStyle='#e8c388';c.fillRect(0,0,256,30)
   c.fillStyle='#fff9eb';c.beginPath();c.ellipse(128,74,153,49,0,0,Math.PI*2);c.fill()
   c.fillStyle='#e4dfda';c.beginPath();c.moveTo(16,78);c.lineTo(18,37);c.lineTo(39,55);c.lineTo(62,55);c.lineTo(80,33);c.lineTo(85,82);c.fill()
   c.beginPath();c.ellipse(51,82,38,30,0,0,Math.PI*2);c.fill()
   c.fillStyle='#313033';for(const x of [35,67]){c.beginPath();c.arc(x,77,4,0,7);c.fill()}
   c.fillStyle='#ad6666';c.fillRect(48,87,7,4)
   c.fillStyle='#29221b';c.textAlign='center';c.font='italic bold 40px Georgia';c.fillText('Fancy',150,65);c.fillText('Feast',155,101)
   c.font='bold 16px Arial';c.fillStyle='white';c.fillText(['CLASSIC  •  BEEF','OCEAN WHITEFISH','CHICKEN','TURKEY','SALMON','GRAVY','TUNA','SEAFOOD'][k],128,145);c.restore()
  }
 }))
 const wall=new T.CylinderGeometry(.0335,.0335,.033,36,1,true).rotateX(Math.PI/2).rotateZ(-Math.PI/2)
 const lid=new T.CylinderGeometry(.034,.034,.0018,36).rotateX(Math.PI/2)
 const ring=new T.TorusGeometry(.0305,.00092,5,40),pull=new T.TorusGeometry(.006,.0013,6,16)
 const batches=new Map()
 function batch(geo,col,x,y,z,s=1){
  const m=mat(col),key=geo.uuid+m.uuid
  if(!batches.has(key))batches.set(key,{geo,m,poses:[]})
  batches.get(key).poses.push(new T.Matrix4().makeScale(s,s,s).setPosition(x,y,z))
 }
 function stock(x,y,z,k,s=1){
  batch(wall,labels[k],x,y,z,s)
  for(const a of [-1,1])batch(lid,gold,x,y,z+a*.017*s,s)
 }
 for(let i=0;i<24;i++){
  const p=bodies[45+i];p.userData.can=i;make(p,wall,labels[0])
  for(let a of [-1,1])make(p,lid,gold,0,0,a*.017)
  make(p,ring,gold,0,0,.018)
  make(p,pull,gold,.009,0,.019).scale.x=1.45
 }
 const tag=graphic(240,84,c=>{
  c.fillStyle='#fff';c.fillRect(0,0,240,84);c.fillStyle='#202325';c.font='bold 54px Arial';c.fillText('99¢',129,63)
  c.font='bold 13px Arial';c.fillText('FANCY FEAST',5,16);for(let a=7;a<117;a+=4)c.fillRect(a,25,1+a%3,26)
  c.fillStyle='#e9933b';c.fillRect(5,60,103,17)
 })
 const promo=graphic(180,146,c=>{
  c.fillStyle='#142552';c.fillRect(0,0,180,146);c.fillStyle='#ffeb50';c.textAlign='center';c.font='bold 58px Arial';c.fillText('New',90,62);c.fillText('ITEM',90,126)
 })
 const notice=graphic(512,162,c=>{
  c.fillStyle='white';c.fillRect(0,0,512,162);c.fillStyle='#15161b';c.fillRect(32,12,448,32);c.font='bold 24px Arial';c.fillStyle='white';c.textAlign='center';c.fillText('ATTENTION CUSTOMERS',256,37)
  c.fillStyle='black';c.font='bold 27px Arial';['Due to high demand,','our manufacturer is','temporarily out of stock.'].forEach((v,i)=>c.fillText(v,256,79+31*i))
 })
 const holes=graphic(1024,128,c=>{
  c.fillStyle='#dfd9bd';c.fillRect(0,0,1024,128);c.fillStyle='#6c6756'
  for(let i=0;i<44;i++)for(let j=0;j<2;j++){c.beginPath();c.arc(i*24+6,8+j*7,1.6,0,7);c.fill()}
 })
 function shelves(x,angle,main){
  const rack=new T.Group();scene.add(rack);rack.position.x=x;rack.rotation.z=angle
  box(rack,.864,0,.91,.025,4.8,1.82,cream)
  for(let y=-2.4;y<=2.401;y+=1.2)box(rack,.842,y,.9,.035,.034,1.8,steel)
  levels.forEach((z,l)=>{
   box(rack,.65,0,z-.009,.41,4.8,.018,cream)
   box(rack,.441,0,z-.014,.014,4.8,.03,edge)
   const deck=make(rack,new T.PlaneGeometry(4.8,.41).rotateZ(-Math.PI/2),holes,.65,0,z+.0001);deck.castShadow=false
   for(let j=-14;j<=14;j++)sign(rack,.433,j*.165+.023,z-.015,.074,.025,tag)
   for(let j=-32;j<=32;j++){
    let y=.072*j
    if(main&&l===4&&j>=-7&&j<=9)continue
    if(main&&l===3&&j>=-7&&j<=11)continue
    const n=1+Math.abs(3*j+7*l)%5,col=Math.abs(Math.floor(j/4)+l*3)%8
    for(let r=0;r<n;r++)stock(x+Math.cos(angle)*.504,y*Math.cos(angle),z+.018+r*.036,col)
   }
  })
 }
 shelves(0,0,true);shelves(-1.23,Math.PI,false)
 for(let i=0;i<8;i++){
  const n=[3,3,5,5,5,5,4,4][i]
  for(let j=0;j<n;j++)stock(.50,-.077-i*.071,1.028+j*.036,i<2?1:i<6?2:3)
 }
 for(let i=0;i<4;i++)for(let j=0;j<5;j++)stock(.63+i*.069,-.078,1.028+j*.036,1)
 for(const y of [-.055,.254])sign(scene,.429,y,.958,.062,.053,promo)
 sign(scene,.428,.196,.738,.209,.075,notice)
 for(let i=0;i<4;i++)for(let j=0;j<5;j++){
  const y=.48+i*.083,x=.49+j*.071
  box(scene,x,y,.83,.065,.076,.092,0xe3e0d8)
  if(j===0)sign(scene,x-.033,y,.83,.072,.087,labels[7])
 }
 for(let i=0;i<3;i++){
  box(scene,.542,.561+i*.082,1.031,.19,.078,.042,0xeabc18)
  sign(scene,.445,.561+i*.082,1.053,.075,.061,labels[5])
 }
 for(const {geo,m,poses} of batches.values()){
  const inst=new T.InstancedMesh(geo,m,poses.length);poses.forEach((a,i)=>inst.setMatrixAt(i,a));scene.add(inst)
 }
 const tray=bodies[69]
 box(tray,0,0,-.005,.234,.308,.01,0xae7642)
 for(let s of [-1,1]){
  box(tray,.117*s,0,.018,.004,.316,.047,0xbb895a)
  box(tray,0,.154*s,.018,.234,.004,.047,0xc19260)
 }
 box(tray,-.159,0,-.005,.085,.308,.003,0xc89b68).rotation.y=.32
 // Empty metal stock trolley with a black lattice crate at the aisle entrance.
 const cart=new T.Group();scene.add(cart);cart.position.set(-.96,-1.05,0)
 box(cart,0,0,.14,.55,.91,.06,steel)
 for(let i of [-1,1])for(let j of [-1,1]){
  box(cart,i*.26,j*.435,.69,.026,.026,1.08,steel)
  make(cart,new T.CylinderGeometry(.06,.06,.04,18).rotateZ(Math.PI/2),0x292b29,i*.24,j*.39,.07)
 }
 for(let j of [-1,1])box(cart,0,j*.435,1.225,.54,.032,.032,steel)
 box(cart,0,0,1.03,.54,.88,.035,steel)
 for(let j of [-1,1]){
  for(let k=0;k<4;k++)box(cart,0,j*.24,1.08+.055*k,.43,.016,.013,0x202024)
  for(let k=-5;k<=5;k++)box(cart,k*.04,j*.24,1.16,.014,.017,.18,0x202024)
 }
}
