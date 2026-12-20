"""Frozen winner validation on previously unused combined perturbations."""
from atlas_census import *
def winner(t):
 return sum(all(r['reason']=='held' for r in a['pair']) for a in t['cases'])
def settings():
 rng=np.random.default_rng(11853)
 return [[round(rng.uniform(85.05,100),3),round(rng.uniform(.12,.65),3),
          round(rng.uniform(-12,12),2),round(rng.uniform(-3,3),2),
          round(rng.uniform(-12,12),2),round(rng.uniform(-180,180),1)] for _ in range(60)]
def run_case(arg):
 h,p,(g,mu,y,pulse,x,yaw),sub=arg
 # Set initial free-joint X and axial orientation once before first forward.
 original=mj.mj_forward
 count=0
 def initial(m,d):
  nonlocal count
  if not count and not d.time and np.isclose(d.qpos[-6],y/1000):
   assert m.body('item').id==m.nbody-1 and m.jnt_qposadr[-1]==m.nq-7
   d.qpos[-7]=x/1000
   d.qpos[-4:]=np.roll(R.from_euler('z',yaw,degrees=True).as_quat(),1)
   count+=1
  return original(m,d)
 # Prebuild the model before setting the initial condition.
 c.model(sku,h,0,tuple(p['angle']))
 with patch.object(mj,'mj_forward',initial):
  r=evaluate((h,p,(g,mu,y,pulse),sub))
 assert count==1
 return r
if __name__=='__main__':
 out={}
 with ProcessPoolExecutor(2) as pool:
  for h in c.hands:
   tests=read(h,'trials')
   chosen=max(tests,key=winner)
   cases=settings()
   it=iter(pool.map(run_case,[(h,chosen['pose'],row,s) for row in cases for s in [1,2]],chunksize=2))
   out[h]=dict(key=chosen['key'],cases=[dict(condition=row,pair=[next(it),next(it)]) for row in cases])
   print(h,chosen['key'],winner(out[h]),flush=True)
 c.save(root/'validation.json',out)
