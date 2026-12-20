"""Uniform comparison, independently sampled from the clearance survivors."""
from atlas import *
def random_rows(h):
 grid=json.load(open(root/(h+'-grid.json')))
 safe=[row for row in grid if row[5]>=0]
 return [safe[i] for i in np.random.default_rng(5301).choice(len(safe),200,replace=False)]
if __name__=='__main__':
 with ProcessPoolExecutor(3) as pool:
  for h in c.hands:
   poses=[command(h,a) for a in random_rows(h)]
   args=[(h,p,nominal,s) for p in poses for s in (1,2)]
   it=iter(pool.map(evaluate,args,chunksize=3))
   rows=[dict(pose=p,pair=[next(it),next(it)]) for p in poses]
   c.save(root/(h+'-random.json'),rows)
   print(h,sum(all(r['reason']=='held' for r in a['pair']) for a in rows),flush=True)
