"""Replay the complete frozen canonical bag grid with local strain hardening."""
import canonical as c
from strain import instrument
from concurrent.futures import ProcessPoolExecutor, as_completed
from unittest.mock import patch
from pathlib import Path
import os, sys, subprocess, json, itertools, hashlib
from primitives import digest
dest=c.folder/'strain'
scale=.035
def fingerprint(s):
 files=[Path(x) for x in ['strain.py','strain.c','flex_sweep.py','canonical.py','orientation.py','p123.py','pillow.py','primitives.py','strategy_sweep.py','bag_check.py']]+[c.folder/(s+'.json'),c.dest/(s+'-paths.json'),c.out/'web'/'manifest.json']
 return hashlib.sha256(b''.join(p.read_bytes() for p in files)).hexdigest()
def run(job):
 values=[]
 with patch.object(c.mj,'mj_step',instrument(c.mj.mj_step,scale,values)):
  row=c.task(job)
 runs=[r for a in row['cases'] for r in a['runs']]
 for r,v in zip(runs,values,strict=True):
  r['stepMinimum']=v
  r['volume']=min(r['volume'],v)
 for a in row['cases']:
  if any(r['volume']<=0 for r in a['runs']):
   a.update(decision='review',reason='Flex inversion')
 return row
def sweep(s):
 os.environ.update(TRIAL_SKU=s,BAG=s,BAG_NEW='1',P062_PILLOW='1')
 old=json.load(open(c.folder/(s+'.json')))
 assert c.approved(s)['signature']==old['mesh'] and c.mj.__version__==old['engine']
 dest.mkdir(exist_ok=True)
 key=fingerprint(s)
 cache=Path(os.environ.get('STRAIN_CACHE','/tmp/bag-strain'))/key
 cache.mkdir(parents=True,exist_ok=True)
 jobs=list(itertools.product([s],c.hands,c.directions,c.twists))
 paths=[cache/(str(i)+'.json') for i in range(len(jobs))]
 rows=[json.load(open(p)) if p.exists() else None for p in paths]
 with ProcessPoolExecutor(7) as pool:
  futures={pool.submit(run,j):i for i,j in enumerate(jobs) if rows[i] is None}
  for f in as_completed(futures):
   i=futures[f];r=rows[i]=f.result()
   c.save(paths[i],r)
   print(s,sum(a is not None for a in rows),*jobs[i][1:],min((v['stepMinimum'] for a in r['cases'] for v in a['runs']),default=1),flush=True)
 c.save(dest/(s+'.json'),dict(old,rows=rows,source=key,scale=scale))
if __name__=='__main__':
 if len(sys.argv)>1:sweep(sys.argv[1])
 else:
  for sku in ['p123','p062']:subprocess.run([sys.executable,__file__,sku],check=True)
