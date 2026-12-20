"""Frozen pose tests. Never feed these results back into pose selection."""
from can_search import *
def variants(h,p):
 old=[prior['selected'][h],0,0,0,1,1,0]
 return [old,p[:4]+[1,1,p[6]],old[:4]+p[4:6]+[0],p]
if __name__=='__main__':
 d=json.load(open(c.folder/'can-results.json'))
 jobs=[]
 for h,p in d['chosen'].items():
  for i,v in enumerate(variants(h,p)):
   cases=list(itertools.product([91,98],[.19,.41,.60],[-8,4,8])) if i in (0,3) else list(itertools.product(cfg['masses_g'],c.mus,c.offsets))
   jobs.extend((h,i,v,*case,s) for case in cases for s in (1,2))
 with ProcessPoolExecutor(6) as pool:
  results=[[*j,r] for j,r in zip(jobs,pool.map(trial,[(h,v,*rest) for h,i,v,*rest in jobs]),strict=True)]
  c.save(c.folder/'can-checks.json',results)
  for h in hands:
   for i in range(4):
    a=[r['reason']=='held' for k,t,*_,r in results if k==h and t==i]
    print(h,i,sum(x and y for x,y in zip(a[::2],a[1::2])),len(a)//2)
