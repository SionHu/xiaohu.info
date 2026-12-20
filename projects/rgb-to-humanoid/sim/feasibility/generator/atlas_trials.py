"""Pair surviving candidates, then stress six distinct poses and the prior fit."""
from atlas import *
def prior(h):
 yaw,x,y,z,gain,thumb,pitch=json.load(open(c.folder/'can-results.json'))['chosen'][h]
 p,a=c.pose(sku,h,'Top',yaw)
 tilt=R.from_euler('y',pitch,degrees=True)
 p0,m,r,shift,_=ref(h)
 delta=np.subtract(p['close'],p['open'])*gain
 if h!='dex1':delta[:(2 if h=='brainco' else 3)]*=thumb
 return dict(angle=(tilt*R.from_euler('xyz',a,degrees=True)).as_euler('xyz',degrees=True).tolist(),
  entry=(tilt.apply([0,0,.07])-[0,0,.07]).tolist(),shift=(shift+np.array([x,y,z])*.001).tolist(),
  close=(p['open']+delta).tolist(),open=p['open'],direction=tilt.apply([0,0,1]).tolist(),grid=None)
def pick(library):
 # Prefer distinct approach and roll bins, then different z targets.
 order=sorted(library,key=lambda i:min(map(score,library[i]['pair'])),reverse=True)
 picks=[]
 for n in (2,3,4,5,0):
  for i in order:
   if i in picks:continue
   if n and any(library[i]['pose']['grid'][:n]==library[j]['pose']['grid'][:n] for j in picks):continue
   picks.append(i)
   if len(picks)==6:return picks
 raise ValueError(len(picks))
conditions=[list(x)+[0] for x in itertools.product(cfg['masses_g'],c.mus,c.offsets)]
conditions+=[[95.25,.35,0,x] for x in [-4,-2,-1,1,2,4]]
conditions+=[[95.25,.35,y,0] for y in [-20,-15,15,20]]
conditions+=[[95.25,u,0,0] for u in [.05,.10,.20,.25]]
def pair(pool,h):
 rows=json.load(open(root/(h+'-screen.json')))
 passed=[i for i,r in enumerate(rows) if r['run']['reason']=='held']
 fine=pool.map(evaluate,[(h,rows[i]['pose'],nominal,2) for i in passed],chunksize=2)
 lib={}
 rejected={}
 for i,r in zip(passed,fine,strict=True):
  if r['reason']=='held':lib[i]=dict(pose=rows[i]['pose'],pair=[rows[i]['run'],r])
  else:rejected[i]=r
 selected=pick(lib)
 print(h,len(lib),selected,flush=True)
 c.save(root/(h+'-library.json'),dict(poses=lib,rejected=rejected,selected=selected))
def stress(pool,h):
 data=json.load(open(root/(h+'-library.json')))
 plans=[('prior',prior(h))]+[(str(i),data['poses'][str(i)]['pose']) for i in data['selected']]
 jobs=[(h,p,case,s) for _,p in plans for case in conditions for s in (1,2)]
 it=iter(pool.map(evaluate,jobs,chunksize=2))
 report=[]
 for key,p in plans:
  cases=[dict(condition=x,pair=[next(it),next(it)]) for x in conditions]
  print(h,key,[sum(all(r['reason']=='held' for r in a['pair']) for a in group) for group in [cases[:27],cases[27:33],cases[33:37],cases[37:]]],flush=True)
  report.append(dict(key=key,pose=p,cases=cases))
 c.save(root/(h+'-trials.json'),report)
if __name__=='__main__':
 with ProcessPoolExecutor(7) as pool:
  for h in c.hands:pair(pool,h)
  for h in c.hands:stress(pool,h)
