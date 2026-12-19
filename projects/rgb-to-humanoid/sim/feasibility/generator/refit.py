"""Local calibration search. No evaluation condition is used to rank candidates."""
import canonical as c
import numpy as np, json, os, sys, subprocess, itertools
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
from pathlib import Path
from primitives import cached

root=c.folder/'refit'
# Two starting orientations per hand. The pilot targets the four low-performing packages.
poses={
 'p046':[('Top',0),('Top',0),('Top',0)],
 'p010':[('Front',90),('Left',0),('Front',90)],
 'p062':[('Left',0),('Right',0),('Top',45)],
 'p123':[('Right',90),('Right',-90),('Right',-90)]}
def candidate(s,h,i):
 d,t=('Top',0) if i%2==0 else poses[s][c.hands.index(h)]
 plan,angle=c.pose(s,h,d,t)
 rng=np.random.default_rng(i//2)
 op=np.array(plan['open']);cl=np.array(plan['close'])
 if i>=2:
  # Translate the contact center in the product frame. Preserve open pose.
  radius=np.array([.010,.010,.016])
  delta=rng.uniform(-1,1,3)*radius
  gain=rng.uniform(.55,1.45)
  if i<10:
   delta=np.array([0,0,0.])
   gain=[.65,.8,.9,1.25][i//2-1]
  if s=='p010' and i>=10 and i%4<2:delta[2]+=.041
  if s=='p123' and i==2:
   delta=-np.array(plan['shift'])
   import bag_check
   v=bag_check.cfg['hands'][h]
   cl=op+(np.array(v['close'])-op)*dict(dex1=1.32,dex3=1.8,brainco=1.)[h]
   gain=1
  plan['shift']=(np.array(plan['shift'])+delta).tolist()
  close=op+(cl-op)*gain
  if h!='dex1' and i>=10:
   close[0]=cl[0]
   close[1:3]+=rng.uniform(-.12,.12,2)
  plan['close']=close.tolist()
 return plan,angle,d,t

def run(job):
 s,h,i,test=job
 plan,angle,d,t=candidate(s,h,i)
 with patch.object(c,'pose',return_value=(plan,angle)),patch.object(c,'mus',[.15,.35,.65] if test else [.60]),patch.object(c,'offsets',[-10,0,10] if test else [3]):
  row=c.task((s,h,d,t))
 row.update(index=i,shift=plan['shift'],close=plan['close'])
 return row

def score(r):
 a=r['cases'][0]
 if not a['runs']:return -1000
 return (1000*(a['decision']=='placed')-300*(a['decision']=='review')+
  min(x['held']+min(x['lift'],105)-x['error']-.1*x['force']-20*x['rate'] for x in a['runs']))
def sweep(s):
 os.environ.update(TRIAL_SKU=s,BAG=s,BAG_NEW='1',P062_PILLOW='1')
 root.mkdir(exist_ok=True)
 with ProcessPoolExecutor(7) as pool:
  rows=list(pool.map(run,itertools.product([s],c.hands,range(40),[False])))
  best=[max((r for r in rows if r['hand']==h),key=score) for h in c.hands]
  print(s,[(r['hand'],r['index'],r['cases'][0]['decision']) for r in best],flush=True)
  trials=list(pool.map(run,[(s,r['hand'],r['index'],True) for r in best]))
  print(s,[sum(x['decision']=='placed' for x in r['cases']) for r in trials],flush=True)
  c.save(root/(s+'.json'),dict(sku=s,engine=c.mj.__version__,search=rows,rows=trials))
if __name__=='__main__':
 if len(sys.argv)>1:
  assert sys.argv[1] in ('p062','p123')
  sweep(sys.argv[1])
 else:
  for s in ('p062','p123'):subprocess.run([sys.executable,__file__,s],check=True)
