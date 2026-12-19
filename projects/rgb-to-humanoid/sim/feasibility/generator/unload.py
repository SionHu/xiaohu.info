"""Raise the release waypoint to reduce loading against the deck. Command changes only."""
from robust_refit import *
def unload(job):
 s,h,i,mm,mu,off=job
 step=c.mj.mj_step
 def control(m,d,**kw):
  # Reapply only on the 200 Hz command tick, before the first physics substep.
  k=round(d.time*1000)
  if mm and k%5==0 and 3100<k<4850:
   u=np.clip((k-3100)/450 if k<=3950 else (4850-k)/900,0,1)
   d.ctrl[2]+=mm*.001*u*u*(3-2*u)
   # Retain the benchmark's wrist tracking-error cap.
   error=d.ctrl[:3]-d.qpos[:3]
   d.ctrl[:3]=d.qpos[:3]+error/max(1,np.linalg.norm(error)/.003)
  return step(m,d,**kw)
 with patch.object(c.mj,'mj_step',control):
  r=run((s,h,i,True)) if mu is None else probe((s,h,i,mu,off))
 r['release_mm']=mm
 return r
if __name__=='__main__':
 s=sys.argv[1]
 os.environ.update(TRIAL_SKU=s)
 with ProcessPoolExecutor(4) as pool:
  jobs=[(s,h,i,mm,.645,0) for h in c.hands for i in [0,1,4,6,8] for mm in [1,3,6,10,15]]
  rows=list(pool.map(unload,jobs))
  for h in c.hands:
   print(h,[(r['index'],r['release_mm'],round(r['cases'][0]['runs'][0]['rate'],2)) for r in rows if r['hand']==h and r['cases'][0]['decision']=='placed'],flush=True)

def release_study(s):
 os.environ.update(TRIAL_SKU=s)
 with ProcessPoolExecutor(4) as pool:
  rows=list(pool.map(unload,itertools.product([s],c.hands,[0],[0,1,3],[None],[None])))
  c.save(root/(s+'-release.json'),rows)
  for r in rows:print(s,r['hand'],r['release_mm'],sum(a['decision']=='placed' for a in r['cases']),flush=True)
