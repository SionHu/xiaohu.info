"""P123 only. One controller variable, paired physics, no writes to website results."""
from grasp_phase import audit,c,dest
from flex_sweep import fingerprint
from refit import candidate
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import json,hashlib,os,argparse,sys,time
import numpy as np

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def label(pair):
 if not pair:return 'obstructed'
 if min(r['minJ'] for r in pair)<=0:return 'inversion'
 if max(r['rate'] for r in pair)>1:return 'speed'
 if max(r['penetration'] for r in pair)>=2:return 'penetration'
 if min(r['bilateral'] for r in pair)<145:return 'short hold'
 if not all(r['last'] for r in pair):return 'lost'
 return 'held'

def run(job):
 r,i,gain,folder,key=job
 h=r['hand']
 path=folder/(key+'.json')
 if path.exists():
  obj=read(path)
  assert obj['key']==key and obj['decision']==label(obj['pair'])
  return obj
 plan=candidate('p123',h,r['index'])[0]
 op=np.array(plan['open'])
 close=(op+gain*(np.array(plan['close'])-op)).tolist() if gain!=1 else plan['close']
 pair=audit(('p123',True,'selected',r,i),dict(close=close))
 a=r['cases'][i]
 obj=dict(key=key,hand=h,mu=a['mu'],offset=a['offset'],direction=r['direction'],twist=r['twist'],fit=r['index'],gain=gain,command=close,pair=pair,decision=label(pair))
 c.save(path,obj)
 return obj

def main():
 parser=argparse.ArgumentParser()
 parser.add_argument('--gain',required=True,type=float,help='Scale the open-to-close command excursion only')
 parser.add_argument('--out',required=True,type=Path)
 parser.add_argument('--workers',type=int,default=4)
 parser.add_argument('--grid',action='store_true',help='Evaluate the full nine settings per hand for the same SKU')
 args=parser.parse_args()
 assert __debug__ and .5<=args.gain<=1.5 and args.gain!=1
 assert not args.out.resolve().is_relative_to(c.folder.parents[4])
 os.environ.update(TRIAL_SKU='p123',BAG='p123',BAG_NEW='1',P062_PILLOW='1')
 rows=read(dest/'p123-selected.json')['rows']
 hashes={f:sha(f) for f in ['pilot.py','grasp_phase.py','flex_select.py','refit.py','libstrain.so']}
 key=c.digest([fingerprint('p123'),hashes,c.mj.__version__,rows])
 folder=args.out/'cache'
 folder.mkdir(exist_ok=True,parents=True)
 ids=list(range(9)) if args.grid else [4,6,7]
 protocol=dict(sku='p123',metric='bilateral lift and hold',cutoff_ms=2100,hash=key,source=hashes,engine=c.mj.__version__,settings=ids,variable='closure excursion',arms=[1,args.gain])
 out=args.out/c.digest(protocol)
 out.mkdir(exist_ok=True)
 c.save(out/'protocol.json',protocol)
 todo=[(r,i,g,folder,c.digest([key,r['hand'],i,g])) for r in rows for i in ids for g in [1,args.gain]]
 with ProcessPoolExecutor(args.workers) as pool:results=list(pool.map(run,todo))
 old=read(dest/'p123-new-scores.json')['selected']
 for j,r in enumerate(rows):
  for n,i in enumerate(ids):
   b=results[2*(j*len(ids)+n)]
   assert (old[9*j+i][0]=='held')==(b['decision']=='held'),b
 summary=[]
 for h in c.hands:
  a=[r for r in results if r['hand']==h]
  v=[sum(r['decision']=='held' for r in a[k::2]) for k in [0,1]]
  summary.append([h,*v])
 unsafe=any(r['decision'] in ('inversion','obstructed') for r in results)
 regress=any(x['decision']=='held' and y['decision']!='held' for x,y in zip(results[::2],results[1::2]))
 gain=any(b>a for _,a,b in summary)
 issues=lambda a:sum(r['decision'] in ('speed','penetration') for r in a)
 gate='Invalid geometry' if unsafe else 'Keep baseline' if regress or not gain or issues(results[1::2])>issues(results[::2]) else 'Eligible for independent validation' if args.grid else 'Eligible for the P123 grid'
 c.save(out/'results.json',dict(protocol=protocol,summary=summary,gate=gate,rows=results))
 print(out,summary,gate,flush=True)
if __name__=='__main__':main()
