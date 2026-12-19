"""Repeat the frozen P062 grid under an alternative flex model."""
import os
os.environ.update(P062_PILLOW='1',BAG='p062',BAG_NEW='1')
from bag_sweep import *
from bag_check import volumes
assert pillow
base=json.loads((out.parent/'discovery/map.json').read_text())
dest=out.parent/'pillow'
def pair(x,z):
 grid=pts.reshape(5,3,7,3)
 def section(j):
  p=grid[:,j]
  q=np.array([[np.interp(z/1000,a[:,2],a[:,b]) for b in range(3)] for a in p])
  return [x/1000,np.interp(x/1000,q[:,0],q[:,1]),z/1000]
 return [section(0),section(2)]
sites=[dict(s,pair=pair(s['x'],s['z'])) for s in base['sites']]
def trial(c):
 i,n,r,mu,off=[c[k] for k in ('id','hand','site','mu','offset')]
 t=sites[r];s=t['side']
 mr=model(n,side=s)
 checks=[];rest=volumes(pts[None])
 for sub in [1,2]:
  samples=[]
  result,f=test(n,mr,mu,off,sub,t['z']/1000,x0=t['x']/1000,side=s,samples=samples)
  if sub==1:rr,frames=result,f
  assert len(samples)==741
  checks.append(float((volumes(np.array(samples))/rest).min()))
 half=result
 ratio=float((volumes(np.array([f[1] for f in frames]))/rest).min())
 flag='Mesh inversion' if min(ratio,*checks)<=0 else 'Joint speed above limit' if max(rr['rate'],half['rate'])>1 else 'Timestep disagreement' if rr['status']!=half['status'] else ''
 case=dict(id=i,hand=n,site=r,region=t['name'],x=t['x'],height=t['z'],side=s,mu=mu,offset=off,**rr,repeat=half['status'],repeatLift=half['lift'],repeatRate=half['rate'],repeatOverlap=half['overlap'],minSignedVolumeRatio=round(ratio,6),min5ms=checks[0],repeatMin5ms=checks[1],flag=flag,decision='review' if flag else rr['status'],lifted=not flag and min(rr['lift'],half['lift'])>=20)
 assert len(frames)==75
 if __name__!='pillow_sweep' or dest.exists():
  (dest/f'{i}.json').write_text(json.dumps(frames,separators=(',',':'),allow_nan=False))
 print(i,n,r,case['decision'],flag,round(min(checks),3),rr['overlap'],flush=True)
 return case
if __name__=='__main__':
 dest.mkdir(exist_ok=True)
 with ProcessPoolExecutor(6) as pool:cases=list(pool.map(trial,base['cases']))
 (dest/'map.json').write_text(json.dumps(dict(engine=mj.__version__,sites=sites,points=pts.tolist(),cells=cells,cases=cases),default=int,allow_nan=False))
 with (dest/'results.csv').open('w') as f:
  w=csv.DictWriter(f,fieldnames=cases[0],lineterminator='\n');w.writeheader();w.writerows(cases)
