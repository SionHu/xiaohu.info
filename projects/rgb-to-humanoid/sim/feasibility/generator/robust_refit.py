"""Screen additional rigid-package fits and validate near both medium and high friction."""
from refit import *
def probe(job):
 s,h,i,mu,off=job
 plan,angle,d,t=candidate(s,h,i)
 with patch.object(c,'pose',return_value=(plan,angle)),patch.object(c,'mus',[mu]),patch.object(c,'offsets',[off]):
  row=c.task((s,h,d,t))
 row.update(index=i,shift=plan['shift'],close=plan['close'])
 return row
def screen(s):
 os.environ.update(TRIAL_SKU=s,BAG=s,BAG_NEW='1',P062_PILLOW='1')
 with ProcessPoolExecutor(5) as pool:
  rows=list(pool.map(probe,itertools.product([s],c.hands,range(200),[.645],[-2])))
  picks=[];checks=[]
  for h in c.hands:
   options=sorted([r for r in rows if r['hand']==h],key=score,reverse=True)[:8]
   ids=[o['index'] for o in options]
   more=list(pool.map(probe,itertools.product([s],[h],ids,[.34,.64],[-7,7])))
   checks.extend(more)
   def rank(o):
    results=[o]+[m for m in more if m['index']==o['index']]
    return (sum(m['cases'][0]['decision']=='placed' for m in results),sum(score(m) for m in results))
   best=max(options,key=rank)
   print(s,h,best['index'],rank(best),flush=True)
   picks.append((s,h,best['index'],True))
  trials=list(pool.map(run,picks))
  print(s,[sum(x['decision']=='placed' for x in r['cases']) for r in trials],flush=True)
  c.save(root/(s+'.json'),dict(sku=s,engine=c.mj.__version__,search=rows,validation=checks,rows=trials))
if __name__=='__main__':screen(sys.argv[1])
