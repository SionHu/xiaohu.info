from p123 import *
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import csv
model=lru_cache(None)(make)
def one(args):
 i,(n,depth,mu,off)=args
 mr=model(n)
 rr,f=test(n,mr,mu,off,1,depth/1000)
 half,_=test(n,mr,mu,off,2,depth/1000)
 case=dict(id=i,hand=n,height=depth,mu=mu,offset=off,**rr,repeat=half['status'],repeatLift=half['lift'],repeatRate=half['rate'],repeatOverlap=half['overlap'])
 case['decision']='review' if (rr['status']=='placed')!=(half['status']=='placed') or max(half['rate'],rr['rate'])>1 else rr['status']
 (out/f'{i}.json').write_text(json.dumps(f,separators=(',',':'),allow_nan=False))
 print(i,n,case['decision'],rr['force'],flush=True)
 return case
if __name__=='__main__':
 with ProcessPoolExecutor(6) as pool:cases=list(pool.map(one,enumerate(product(['dex1','dex3','brainco'],([255,268,280] if chips else [245,255,268]),[.15,.35,.65],[-10,0,10]))))
 (out/'results.json').write_text(json.dumps(cases,indent=1)+'\n')
 with (out/'results.csv').open('w') as f:
  w=csv.DictWriter(f,fieldnames=cases[0],lineterminator='\n');w.writeheader();w.writerows(cases)
