"""Generate fresh 1 ms nominal contact snapshots at the end of closure."""
from primitives import *
from run import build,trial as stack,np

def snapshot(args):
 n,t=args
 sku=os.environ['TRIAL_SKU']
 if sku=='beef-profile':
  cfg=json.load(open('beef-profile.json'))
  v=cfg['hands'][n];h=cfg['height_mm']/1000
  m,r=build(n,cfg['diameter_mm']/2000,h,cfg['masses_g'][0]/1000,v['tilt'],profile=True)
  c=np.array(v['center'])-r.inv().apply([t['x']/1000,0,t['z']/1000-h/2])
  a,f=stack(n,(m,r),(v['open'],v['close'],c),.35,0,save=True)
  poses,contacts,force=f[20]
  frame=[poses[:-2],poses[-1:],contacts,force]
 elif sku in ('p123','p062'):
  from p123 import make,test
  a,f=test(n,cached(make,n,side=t['side']),.35,0,1,t['z']/1000,x0=t['x']/1000,side=t['side'])
  frame=f[17]
 else:
  from packaged import simulate
  a,f=simulate(sku,n,t,.35,0,1)
  frame=f[37]
 return dict(hand=n,site=t['name'],status=a['status'],lift=a['lift'],frame=frame)

if __name__=='__main__':
 for sku,s in json.load(open(out/'sites.json')).items():
  approved(sku)
  os.environ.update(TRIAL_SKU=sku,BAG=sku,BAG_NEW='1',P062_PILLOW='1')
  with ProcessPoolExecutor(3) as workers:
   shots=list(workers.map(snapshot,itertools.product(hands,s)))
  (out/(sku+'-closure.json')).write_text(json.dumps(shots,allow_nan=False,separators=(',',':')))
  print(sku,flush=True)
