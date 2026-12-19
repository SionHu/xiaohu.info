import {choosePose} from './orientation.mjs?v=41'
import {fit,applyFit} from './contact-ik.mjs?v=41'
import {directions} from './paths.mjs?v=41'
import load from '../mujoco.js'
import {compile} from './trial-engine.mjs?v=36'
self.onmessage=async({data:{sku,hand,site,engine,method='fixed'}})=>{
 let solver
 try{
  const [mj,response]=await Promise.all([load(),fetch('primitives/web/'+sku+'-'+hand+'-'+site.side+'.json?v=41')])
  if(!response.ok)throw Error('Could not load the '+hand+' model')
  const p=await response.json()
  if(p.engine!==engine)throw Error('Refresh to load the latest model')
  let plan=method==='fixed'?null:await fit(mj,p,sku,hand,site,method)
  if(method==='directional'&&!plan.entry)plan=search(mj,p,sku,hand,site,plan)
  if(method==='orientation'&&!plan.entry){
   const seed=search(mj,p,sku,hand,site,plan)
   plan=choosePose(seed,plan.frames,candidate=>{
    const model=structuredClone(p)
    applyFit(model,sku,site,candidate,hand)
    const probe=compile(mj,model,sku,hand)
    try{return probe.run(site,.48,0)}finally{probe.dispose()}
   })
  }
  if(plan)applyFit(p,sku,site,plan,hand)
  solver=compile(mj,p,sku,hand)
  for(const i of [4,0,1,2,3,5,6,7,8]){
   const row=solver.run(site,[.15,.35,.65][Math.floor(i/3)],(i%3-1)*10)
   self.postMessage({i,row,plan:i===4?plan:null})
  }
 }catch(error){self.postMessage({error:error.message||String(error)})}
 finally{solver?.dispose()}
}

// Custom targets have no stored native plan. Run a separate browser search.
// Keep the original opening and use matched path and closure alternatives.
function search(mj,p,sku,hand,site,seed){
 const keys=p.plans[sku==='p010'&&site.z===233?1:0].keys
 const probes=[]
 for(const path of directions(sku,site))for(const blend of [false,true]){
  const close=seed.close.map((v,i)=>{
   const [lo,hi]=p.limits[i]
   const neutral=Math.max(lo,Math.min(hi,keys[2][3+i]))
   return blend ? .9*neutral+.1*v : v
  })
  const candidate={...path,fit:blend?'neutral blend':'contact',close,shift:seed.shift.map(x=>blend ? .25*x : x)}
  const model=structuredClone(p)
  applyFit(model,sku,site,candidate,hand)
  const trial=compile(mj,model,sku,hand)
  try{
   const {decision,runs,reason}=trial.run(site,.48,0)
   const held=Math.min(...runs.map(r=>r.held))
   const score=12*Number(['stack','placed'].includes(decision))+held/80+
    Math.min(1,Math.min(...runs.map(r=>r.lift))/105)-4*Number(!!reason)-3*Number(decision==='blocked')-
    20*Number(reason==='Initial overlap')
   probes.push({...candidate,screen:{mu:.48,decision,score}})
  }finally{trial.dispose()}
 }
 const best=probes.reduce((a,b)=>a.screen.score>=b.screen.score?a:b)
 if(best.screen.score<=-20)throw Error('No valid starting pose. Move the target.')
 return {...best,probes,browserSearch:true}
}
