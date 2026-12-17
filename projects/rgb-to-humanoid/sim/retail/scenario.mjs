// Repeatable model parameters, applied before MuJoCo compiles inertias and collision geometry.
export function scenario(seed){
 if(!seed)return {seed:0,mass:.09,friction:1.5,shelf:0,offsets:Array.from({length:8},()=>[0,0])}
 let x=seed>>>0
 const rand=()=>((x=(Math.imul(x,1664525)+1013904223)>>>0)/4294967296)
 const vary=(a,b)=>+(a+(b-a)*rand()).toFixed(4)
 return {seed,mass:vary(.076,.108),friction:vary(1.15,1.7),shelf:vary(-.007,.007),offsets:Array.from({length:8},()=>[vary(-.02,.02),vary(-.022,.022)])}
}
export function configure(xml,env){
 if(!env.seed)return xml
 const k=xml.indexOf('<geom name="shelf0"')
 if(k<0)throw Error('Missing rack')
 return xml.slice(0,k)+xml.slice(k)
 .replace(/<geom [^>]*>/g,g=>{
  if(g.includes('mass=".09"'))return g.replace('mass=".09"',`mass="${env.mass}"`)
  if(g.includes('name="bench"')||g.includes('type="plane"'))return g
  return g.replace(/pos="([^"]+)"/,(_,s)=>{
   const v=s.split(' ').map(Number);v[2]+=env.shelf;return 'pos="'+v.join(' ')+'"'
  })
 })
 .replace(/<body name="can(\d+)" pos="([^"]+)"/g,(_,id,p)=>{
  const v=p.split(' ').map(Number),d=env.offsets[Math.floor(id/3)]
  return '<body name="can'+id+'" pos="'+[v[0]+d[0],v[1]+d[1],v[2]].join(' ')+'"'
 })
}
