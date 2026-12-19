"""Only change center and closure settings. Call the original paired benchmark for scoring."""
from primitives import *
from unittest.mock import patch
from contextlib import ExitStack
import numpy as np
dest=out.parent/'strategies'
def one(job,override=None):
 method,n,i,mu,off=job;sku=os.environ['TRIAL_SKU']
 t=json.load(open(out/'sites.json'))[sku][i]
 plan=override or json.load(open(dest/(sku+'-plans.json')))[method][n][i]
 import run
 from scipy.spatial.transform import Rotation as R
 capture=mu==.35 and off==0
 shot=[]
 def record(fn,idx):
  def wrapped(*args,**kw):
   a,f=fn(*args,**kw)
   if capture and not shot:shot.append(f[idx])
   return a,f
  return wrapped
 with ExitStack() as ctx:
  def swap(module,key,func):ctx.enter_context(patch.object(module,key,func))
  if sku=='beef-profile':
   original=run.trial
   def wrap(hand,model,old,*args,**kw):
    params=(plan['open'],plan['close'],old[2]-model[1].inv().apply(plan['shift'] if n=='dex1' else R.from_euler('z',-90,degrees=True).apply(plan['shift'])))
    a,f=original(hand,model,params,*args,entry=plan.get('entry'),save=capture and not shot,**kw)
    if f:
     links,contacts,force=f[20]
     shot.append([links[:-2],links[-1:],contacts,force])
    return a,f
   swap(run,'trial',wrap)
  else:
   if sku in ('p123','p062'):
    import bag_check as bag
    # Compile the unmodified model before changing any plan. Pad mounts stay fixed.
    m,rot=cached(bag.make,n,side=t['side'])
    swap(bag,'test',record(bag.test,17))
    v=bag.cfg['hands'][n]
    gain=({'dex1':.61,'dex3':.76,'brainco':.86} if sku=='p062' else {'dex1':1.32,'dex3':1.8,'brainco':1.0})[n]
   else:
    import packaged as pack
    m,rot=pack.make(sku,n,t['side'])
    swap(pack,'simulate',record(pack.simulate,37))
    v=pack.cfg[n]
    gain={'dex1':1.35,'dex3':1.38,'brainco':1.30}[n] if sku=='p010' and t['z']==233 else .88
   op=np.array(plan['open'])
   # Invert the preset gain so the original controller receives the IK setpoint.
   cl=op+(np.array(plan['close'])-op)/gain
   local=R.from_euler('y',90*t['side'],degrees=True).apply(plan['shift'])
   ctx.enter_context(patch.dict(v,entry=plan.get('entry',[0,0,0]),open=op.tolist(),preshape=op.tolist(),center=np.array(v['center'])-rot.inv().apply(local),close=cl.tolist()))
  row=trial((n,t,mu,off))
  if shot:row['frame']=shot[0]
  return row
if __name__=='__main__':
 if len(sys.argv)==1:
  for sku in ['p123','p062','beef-profile','p046','p010']:
   subprocess.run([sys.executable,__file__,sku],check=True)
 else:
  sku=sys.argv[1];os.environ.update(TRIAL_SKU=sku,BAG=sku,BAG_NEW='1',P062_PILLOW='1')
  mesh=approved(sku)['signature'];sites=json.load(open(out/'sites.json'))[sku]
  import mujoco
  with ProcessPoolExecutor(6) as pool:
   for method in os.getenv('METHODS','contact huro').split():
    if method=='huro':
     source=dest/(sku+'-plans.json')
     frozen=hashlib.sha256(source.read_bytes()).hexdigest()
     assert all('screen' in r for group in json.load(open(source))[method].values() for r in group)
    jobs=itertools.product([method],hands,range(3),[.15,.35,.65],[-10,0,10])
    rows=list(pool.map(one,jobs))
    report=dict(sku=sku,mesh=mesh,engine=mujoco.__version__,method=method,sites=sites,cases=rows)
    if method=='huro':
     assert frozen==hashlib.sha256(source.read_bytes()).hexdigest()
     report['planHash']=frozen
    (dest/f'{sku}-{method}.json').write_text(json.dumps(report,allow_nan=False,default=float,separators=(',',':')))
