"""CPU-only P118 pose search. Run from the generator folder with python can_search.py."""
from p118 import *
from pathlib import Path
prior=json.load(open(c.folder/'p118.json'))
hands=c.hands
screen=[(100,.17,-9),(100,.17,9),(100,.32,0)]
tune=list(itertools.product([85.05,100],[.16,.29,.58],[-11,1,11]))
def candidates(h):
 rng=np.random.default_rng(118)
 old=prior['selected'][h]
 plans=[[old,0,0,0,1,1,0]]
 for yaw in dict.fromkeys([old,0,45,-45,90,-90,25,65,135,180,-135]):
  for g in [1.18,1.4]:
   for y in [-5,0,5]:
    plans.append([yaw,0,y,0,g,1,0])
 for i in range(36):
  plans.append([int(rng.choice([old,0,45,90,-90])),*rng.integers([-5,-7,-4],[6,8,4]).tolist(),round(rng.uniform(.95,1.5),2),round(rng.uniform(.8,1.3),2),int(rng.choice([-10,-5,5,10]))])
 return plans
def rank(row):
 runs=row['runs']
 def cost(r):
  if 'peak' not in r:return 10000
  return (140-r['held'])*2+r['peak']+10*r['share']+r['tilt']+r['drop']+100*max(0,r['rate']-1)
 v=list(map(cost,runs))
 return (sum(r['reason']=='held' for r in runs),-max(v)-sum(v)/len(v))
def refine(rows):
 rng=np.random.default_rng(250)
 best=sorted(rows,key=rank,reverse=True)[:6]
 return [np.round(np.array(r['pose'])+rng.normal(size=7)*[6,2,2,1,.09,.07,2],3).tolist() for r in best for _ in range(5)]
def search(pool):
 def batch(plans,conditions):
  jobs=[(h,p,*case,1) for h in hands for p in plans[h] for case in conditions]
  it=iter(pool.map(trial,jobs))
  return {h:[dict(pose=p,runs=[next(it) for _ in conditions]) for p in plans[h]] for h in hands}
 rows=batch({h:candidates(h) for h in hands},screen)
 more=batch({h:refine(rows[h]) for h in hands},screen)
 plans={}
 for h in hands:
  rows[h]+=more[h]
  plans[h]=[rows[h][0]['pose']]
  for r in sorted(rows[h],key=rank,reverse=True):
   if r['pose'] not in plans[h]:plans[h].append(r['pose'])
   if len(plans[h])==9:break
  print(h,len(rows[h]),sum(rank(r)[0]==3 for r in rows[h]),plans[h][1],flush=True)
 final=batch(plans,tune)
 chosen={h:max(final[h],key=rank)['pose'] for h in hands}
 print(chosen,flush=True)
 return dict(screen=screen,tune=tune,rows=rows,final=final,chosen=chosen)
if __name__=='__main__':
 c.approved(sku)
 with ProcessPoolExecutor(6) as pool:
  data=search(pool)
  c.save(c.folder/'can-search.json',data)
  jobs=[(h,p,*case) for h in hands for p in [prior['selected'][h],data['chosen'][h]] for case in itertools.product(cfg['masses_g'],c.mus,c.offsets,[1,2])]
  results=[[*j,r] for j,r in zip(jobs,pool.map(trial,jobs),strict=True)]
  c.save(c.folder/'can-results.json',dict(chosen=data['chosen'],tests=results))
