"""Search on calibration conditions only. Controller sees tactile signals, not trial metadata."""
from run import *
from functools import lru_cache
from concurrent.futures import ProcessPoolExecutor
from scipy.stats import qmc
from reflex import Reflex
import os
limits=np.array([a['velocity'] for a in json.load(open('../drives.json'))['brainco']])
@lru_cache(None)
def rig(shape,dt):
 tray=shape=='tray'
 m,r=build('brainco',.040005 if tray else .03302,.02921 if tray else .03683,.09,18,profile='tray' if tray else shape=='profile')
 m.opt.timestep=.001/dt
 return m,r
def evaluate(arg):
 shape,v,mu,x,y,dt,fb=arg
 model=rig(shape,dt)
 loads=[]
 def sample(k,m,d,s):
  if k>=500:loads.append(sum(p[0] for p in s))
 ref=Reflex(*fb) if fb else None
 res,_=trial('brainco',model,(v['open'],v['close'],v['center']),mu,0,observed=np.array([[x,y],[180-x,-y]])/1000,substeps=dt,feedback=ref,audit=sample)
 speed=max(res['peakRate']/limits)
 return [int(res['status']=='stack' and speed<=1),res['status'],res['error'],round(speed,3),round(max(loads),2),res['held'],res['penetration'],ref.events[:1] if fb else []]
def candidates(tray):
 seed=json.load(open('planner-seeds.json'))['tray' if tray else 'profile']
 yield seed
 if tray:
  p=json.load(open('planner-seeds.json'))['focus']
  yield p
  for u in qmc.Halton(8,seed=28).random(360):
   q=np.array(p['close'])
   q[0]=np.clip(q[0]+.19*(u[0]-.5),1.28,1.515)
   q[1]+=.18*(u[1]-.5)
   q[2:]+=.21*(u[2]-.5)+.08*(u[3]-.5)*np.linspace(1,-1,4)
   center=np.array(p['center'])+(u[4:7]-.5)*[.012,.005,.014]
   yield dict(p,center=center.round(6).tolist(),open=[q[0],0]+[.15+u[7]*.12]*4,close=q.tolist())
  return
 rot=rig('tray' if tray else 'profile',1)[1]
 for u in qmc.Halton(7,seed=16).random(96):
  x,y,z=(u[:3]-.5)*[.016,.014,.014]
  center=np.array(seed['center'])+rot.inv().apply([x,y,z])
  thumb=.15+.22*u[3];curl=.46+.30*u[4]
  spread=(u[5]-.5)*.14
  angle=1.35+.165*u[6]
  yield dict(seed,center=center.round(6).tolist(),open=[angle,*seed['open'][1:]],close=np.round([angle,thumb,curl+spread,curl+.33*spread,curl-.33*spread,curl-spread],5).tolist())
def rank(r):
 a=r['tests']
 return (sum(v[0] for v in a),sum(v[1]=='stack' for v in a),-sum(v[1]=='collision' or v[3]>1 for v in a),sum(v[5] for v in a),-sum(min(v[2],40)+.09*v[4]+2*v[6] for v in a))
def search(tray,pool):
 tag='tray' if tray else 'profile'
 plans=[dict(plan=v,tests=[]) for v in candidates(tray)]
 for n,(mu,x,y,dt) in enumerate([(.51 if tray else .43,.35,-.45,1),(.38 if tray else .24,-.45,.35,1),(.58,.55,.3,1),(.43,-.35,-.4,2),(.49 if tray else .27,.25,.5,2)]):
  shapes=[tag] if tray or n==0 else [tag,'cylinder']
  args=[(s,v['plan'],mu,x,y,dt,False) for v in plans for s in shapes]
  for i,res in enumerate(pool.map(evaluate,args)):plans[i//len(shapes)]['tests'].append(res)
  plans.sort(key=rank,reverse=True)
  print(tag,n,len(plans),sum(r['tests'][-1][0] for r in plans),rank(plans[0]),flush=True)
  Path('/tmp/'+tag+'-'+str(n)+'.json').write_text(json.dumps(plans))
  if n==4:Path('../brainco-'+tag+'.json').write_text(json.dumps(plans,indent=2)+'\n')
  plans=plans[:[24,14,8,5,3][n]]
 return plans
if __name__=='__main__':
 with ProcessPoolExecutor(6) as pool:
  for tray in ([True] if len(sys.argv)>1 else [True,False]):search(tray,pool)
