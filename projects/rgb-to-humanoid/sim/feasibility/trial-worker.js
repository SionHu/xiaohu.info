import load from '../mujoco.js'
import {compile} from './trial-engine.mjs?v=36'
self.onmessage=async({data:{sku,hand,site,engine}})=>{
 let solver
 try{
  const [mj,response]=await Promise.all([load(),fetch('primitives/web/'+sku+'-'+hand+'-'+site.side+'.json?v=36')])
  if(!response.ok)throw Error('Could not load the '+hand+' model')
  const p=await response.json()
  if(p.engine!==engine)throw Error('Refresh to load the latest model')
  solver=compile(mj,p,sku,hand)
  for(const i of [4,0,1,2,3,5,6,7,8]){
   const row=solver.run(site,[.15,.35,.65][Math.floor(i/3)],(i%3-1)*10)
   self.postMessage({i,row})
  }
 }catch(error){self.postMessage({error:error.message||String(error)})}
 finally{solver?.dispose()}
}
