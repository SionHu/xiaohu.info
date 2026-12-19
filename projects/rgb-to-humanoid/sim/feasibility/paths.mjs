// Approach starts relative to the base path, in world metres.
export function lengthFor(sku,site){
 if(sku==='beef-profile')return .07
 if(sku==='p062'||sku==='p123')return .11
 return site.side ? .145 : .155
}
export function directions(sku,site){
 const s=site.side,axis=[s,0,s?0:1],base=['left','top','right'][s+1]
 const variants=[{direction:base,entry:[0,0,0]}]
 for(const sign of [-1,1]){
  const paired=sku==='p123',end=sign<0?'front':'back'
  const tangent=paired?[.8,.6*sign,0]:s?[0,.6*sign,.8]:[sign,0,0]
  const direction=paired?'paired '+end:base+' + '+(s?end:sign<0?'left':'right')
  const entry=axis.map((x,i)=>lengthFor(sku,site)*((Math.sqrt(.75)-1)*x+.5*tangent[i]))
  variants.push({direction,entry})
 }
 return variants
}
