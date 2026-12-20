from atlas import *
import warnings
def batch(pool,h,plans):
 results=pool.map(evaluate,[(h,p,nominal,1) for p in plans],chunksize=3)
 return [dict(pose=p,run=r) for p,r in zip(plans,results,strict=True)]
def mutate(h,rows):
 from copy import deepcopy
 rng=np.random.default_rng(432)
 lim=ref(h)[1]
 ranges=lim.jnt_range[lim.actuator_trnid[3:,0]]
 for i in diversify(rows,24):
  for _ in range(4):
   p=deepcopy(rows[i]['pose'])
   p['parent']=i
   p['shift']=(np.array(p['shift'])+rng.normal(0,.002,3)).tolist()
   p['close']=np.clip(p['close']+rng.normal(size=len(ranges))*(ranges[:,1]-ranges[:,0])*.045,*ranges.T).tolist()
   yield p
if __name__=='__main__':
 warnings.filterwarnings('ignore',message='Gimbal lock detected.*')
 with ProcessPoolExecutor(7) as pool:
  for h in c.hands:
   rows=batch(pool,h,sample(h))
   rows+=batch(pool,h,list(mutate(h,rows)))
   print(h,len(rows),sum(x['run']['reason']=='held' for x in rows),flush=True)
   c.save(root/(h+'-screen.json'),rows)
