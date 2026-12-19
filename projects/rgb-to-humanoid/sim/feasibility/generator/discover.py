"""P062 surface sampler and paired contact trials. Run from generator/."""
import os
os.environ.update(BAG='p062',BAG_NEW='1')
from bag_sweep import *
from bag_check import volumes
directory=out.parent/'discovery'
hands=['dex1','dex3','brainco']
def targets():
 grid=pts.reshape(*shape,3)
 # Sample opposing front/back triangles with matching material coordinates.
 for row,(k,f,label) in enumerate([(4,.70,'Tip'),(3,.72,'Shoulder'),(2,.50,'Middle'),(1,.44,'Lower')]):
  for s in [-1,0,1]:
   if row>=2 and not s:continue # no lateral access to core
   i=2+s
   pair=(1-f)*grid[i,[0,2],k]+f*grid[i,[0,2],k+1]
   x,y,z=np.round(pair.mean(axis=0)*1000,2)
   yield dict(name=label+' '+['left','center','right'][s+1],x=x,z=z,side=s if row>=2 else 0,pair=pair.round(6).tolist())
sites=list(targets())
def run(arg):
 i,(n,r,mu,off)=arg
 t=sites[r];s=t['side']
 mr=model(n,side=s)
 a,b=[test(n,mr,mu,off,j,t['z']/1000,x0=t['x']/1000,side=s) for j in [1,2]]
 rr,frames=a
 half=b[0]
 ratio=float((volumes(np.array([f[1] for f in frames]))/volumes(pts[None])).min())
 flag='Mesh inversion' if ratio<=0 else 'Joint speed above limit' if max(rr['rate'],half['rate'])>1 else 'Timestep disagreement' if rr['status']!=half['status'] else ''
 case=dict(id=i,hand=n,site=r,region=t['name'],x=t['x'],height=t['z'],side=s,mu=mu,offset=off,**rr,repeat=half['status'],repeatLift=half['lift'],repeatRate=half['rate'],repeatOverlap=half['overlap'],minSignedVolumeRatio=round(ratio,6),flag=flag,decision='review' if flag else rr['status'],lifted=not flag and min(rr['lift'],half['lift'])>=20)
 assert len(frames)==75
 (directory/f'{i}.json').write_text(json.dumps(frames,separators=(',',':'),allow_nan=False))
 print(i,n,r,case['decision'],flush=True)
 return case
if __name__=='__main__':
 directory.mkdir(exist_ok=True)
 jobs=list(enumerate(product(hands,range(len(sites)),[.15,.35,.65],[-10,0,10])))
 with ProcessPoolExecutor(6) as pool:cases=list(pool.map(run,jobs))
 (directory/'map.json').write_text(json.dumps(dict(engine=mj.__version__,sites=sites,points=pts.tolist(),cases=cases),allow_nan=False))
 with (directory/'results.csv').open('w') as f:
  w=csv.DictWriter(f,fieldnames=cases[0],lineterminator='\n');w.writeheader();w.writerows(cases)
