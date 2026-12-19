"""Run from generator. One process per SKU isolates the flex model switches."""
import sys,os,json,itertools,subprocess,hashlib
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from mesh_gate import approved,root
out=root/'primitives'
hands=['dex1','dex3','brainco']
def digest(sites):
 return hashlib.sha256(json.dumps(sites,sort_keys=True,allow_nan=False).encode()).hexdigest()

def package_trial(sku,n,t,mu,off,sub):
 # Legacy package experiments initialized Dex3 distal thumb at +0.04 rad.
 # Give all three benchmark methods the same in-range starting convention.
 from packaged import simulate,cfg
 from unittest.mock import patch
 if n=='dex3' and 'preshape' not in cfg[n]:
  with patch.dict(cfg[n],preshape=[0,.04,0,.35,.42,.35,.42]):
   return simulate(sku,n,t,mu,off,sub)
 return simulate(sku,n,t,mu,off,sub)

def trial(job):
 n,t,mu,off=job
 from run import np,mj,specs,trial as stack,build
 sku=os.environ['TRIAL_SKU']
 runs=[]
 for sub in (1,2):
  if sku in ('p062','p123'):
   from bag_check import test,volumes,pts,make
   samples=[]
   a,frames=test(n,cached(make,n,side=t['side']),mu,off,sub,t['z']/1000,x0=t['x']/1000,side=t['side'],samples=samples)
   assert len(samples)==741
   ref=volumes(pts[None])
   a['volume']=float((volumes(np.array(samples))/ref).min())
   if sub==1:a['volume']=min(a['volume'],float((volumes(np.array([f[1] for f in frames]))/ref).min()))
  elif sku=='beef-profile':
   cfg=json.load(open('beef-profile.json'))
   v=cfg['hands'][n];h=cfg['height_mm']/1000
   model=cached(build,n,cfg['diameter_mm']/2000,h,cfg['masses_g'][0]/1000,v['tilt'],profile=True)
   m,rot=model;m.opt.timestep=.001/sub
   center=np.array(v['center'])-rot.inv().apply([t['x']/1000,0,t['z']/1000-h/2])
   a,_=stack(n,model,(v['open'],v['close'],center),mu,off/1000,substeps=sub)
   limits=[specs[n]['limits'][m.joint(j).name] for j in m.actuator_trnid[3:,0]]
   a['rate']=max(s/l['velocity'] for s,l in zip(a['peakRate'],limits,strict=True))
   assert all(e<=l['effort']*1.000001 for e,l in zip(a['peakEffort'],limits,strict=True))
  else:
   a,_=package_trial(sku,n,t,mu,off,sub)
  runs.append(a)
 a,b=runs
 reason=('Flex inversion' if min(r.get('volume',1) for r in runs)<=0 else
         'Joint speed' if max(r['rate'] for r in runs)>1 else
         'Timestep disagreement' if a['status']!=b['status'] else
         'Bilateral contact' if sku=='p123' and a['status']=='placed' and min(r['bilateral'] for r in runs)<145 else '')
 decision='review' if reason else a['status']
 print(sku,n,t['name'],mu,off,decision,flush=True)
 return dict(hand=n,site=t['name'],mu=mu,offset=off,decision=decision,reason=reason,runs=runs)
@lru_cache(None)
def cached(fn,*args,**kw):return fn(*args,**kw)

if __name__=='__main__':
 file=Path(sys.argv[1]) if len(sys.argv)>1 else out/'sites.json'
 data=json.loads(file.read_text())
 if len(sys.argv)<3:
  for sku in data:
   subprocess.run([sys.executable,__file__,str(file),sku],check=True)
 else:
  sku=sys.argv[2];sites=data[sku];sig=approved(sku)['signature']
  os.environ.update(TRIAL_SKU=sku,BAG=sku,BAG_NEW='1',P062_PILLOW='1')
  assert len(set(t['name'] for t in sites))==len(sites)>0
  for t in sites:
   assert t['side'] in ([0] if sku in ['p123','beef-profile'] else [-1,0,1])
   assert sku!='p123' or t['x']==0
  import mujoco
  with ProcessPoolExecutor(6) as pool:
   rows=list(pool.map(trial,itertools.product(hands,sites,[.15,.35,.65],[-10,0,10])))
  report=dict(sku=sku,mesh=sig,engine=mujoco.__version__,sites=sites,signature=digest(sites),cases=rows)
  dest=out if file.resolve()==(out/'sites.json').resolve() else file.parent/(file.stem+'-results')
  dest.mkdir(exist_ok=True)
  (dest/(sku+'.json')).write_text(json.dumps(report,allow_nan=False,default=float,separators=(',',':')))
