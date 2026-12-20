"""Decouple the existing loaded hold interval from lowering, release and withdrawal."""
from flex_sweep import c,scale,dest
from strain import Material
from primitives import cached
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
import json,os,sys,subprocess,itertools
import numpy as np
from pathlib import Path

def sources(s,hard):
 root=dest if hard else c.folder
 ref=c.folder/'refit'
 yield 'grid',root/(s+'.json')
 if s!='beef-profile':
  yield 'refit',dest/(s+'-refit.json') if hard else ref/(s+'.json')
 if hard:yield 'selected',dest/(s+'-selected.json')
def eligible(s,a):
 n=130 if s=='beef-profile' else 145
 return len(a['runs'])==2 and min(r['held'] for r in a['runs'])>=n

class EndHold(Exception):
 """Stop a pilot after the last hold sample, before lowering."""

def audit(job,pilot=None):
 s,hard,stage,r,i=job
 import run
 h,d,t=r['hand'],r['direction'],r['twist']
 a=r['cases'][i]
 if pilot is None and not eligible(s,a):return None
 can=s=='beef-profile'
 end=1900 if can else 2100 if s in ('p123','p062') else 3100
 seed,angle=c.pose(s,h,d,t)
 if stage!='grid':
  from refit import candidate
  seed,angle,dd,tt=candidate(s,h,r['index'])
  assert (dd,tt,seed['close'],seed['shift'])==(d,t,r['close'],r['shift'])
 if pilot is not None:
  assert s=='p123' and hard
  seed['close']=pilot['close']
 raw=c.mj.mj_step
 reports=[]
 k=0
 def step(m,data,nstep=1):
  nonlocal k,mat,ids,speed,pen,rate,deck,last,dual,force
  if data.time==0:
   k=0;pen=rate=0.;deck=False;last=False;dual=0
   mat=Material(m,data,scale if hard else 1e20) if m.nflex else None
   if mat and not hard:mat.reset()
   js=[int(j) for j in m.actuator_trnid[:,0] if not m.joint(j).name.removeprefix('L_').startswith('a')]
   ids=m.jnt_dofadr[js]
   speed=np.array([run.specs[h]['limits'][m.joint(j).name.removeprefix('L_')]['velocity'] for j in js])
   assert len(js)==len(seed['open'])*(2 if s=='p123' else 1)
   force=np.zeros(6)
  for _ in range(nstep):
   raw(m,data)
   if mat:
    mat.tick()
    if not hard:mat.reset()
   if k<end:
    rate=max(rate,float(np.max(abs(data.qvel[ids])/speed)))
  if k<end and k%5==0:
   links=set()
   for j,ct in enumerate(data.contact):
    g,b=ct.geom
    if g<0 or m.geom_contype[g]!=2:g,b=b,g
    if g<0 or m.geom_contype[g]!=2:continue
    tag=m.geom_contype[b] if b>=0 else 1
    if can and tag==4:deck=True
    if can or tag==1:pen=max(pen,-float(ct.dist))
    if tag!=1 or (can and m.geom_bodyid[b]!=m.nbody-1):continue
    c.mj.mj_contactForce(m,data,j,force)
    if force[0]>.01:
     body=m.geom_bodyid[g]
     if m.body(body).name.startswith('pad_'):body=m.body_parentid[body]
     links.add(int(body))
   if k>=end-(700 if can else 800):
    if mat:up=np.min(data.flexvert_xpos[:,2])-.004>.02
    elif can:up=data.xpos[-1,2]>.08
    else:
     idx=np.flatnonzero(m.geom_contype==1)
     axis=data.geom_xmat[idx,6:9];size=m.geom_size[idx]
     ext=np.sum(abs(axis)*size,axis=1)
     cyl=m.geom_type[idx]==int(c.mj.mjtGeom.mjGEOM_CYLINDER)
     if s=='p010':ext[cyl]=np.linalg.norm(axis[cyl,:2],axis=1)*size[cyl,0]+abs(axis[cyl,2])*size[cyl,1]
     up=min(data.geom_xpos[idx,2]-ext)>.02
    last=bool(up and len(links)>=2)
    if s=='p123':
     left={m.body(j).name.startswith('L_') for j in links}
     last=last and len(left)==2
     dual+=int(last)
  k+=1
  if k==end:
   if pilot is not None:
    assert not data.warning.number.any() and not data.xfrc_applied.any() and not data.qfrc_applied.any()
    assert m.actuator_forcelimited.all() and not m.nmocap and not data.qfrc_actuator[-3*m.nflexvert:].any()
   reports.append(dict(rate=rate,penetration=pen*1000,deck=deck,last=last,bilateral=dual,minJ=mat.low if mat else None))
   if pilot is not None:
    mat.reset()
    raise EndHold
  if mat and k==3701:mat.reset()
 mat=ids=speed=pen=rate=deck=last=dual=force=None
 with patch.object(c.mj,'mj_step',step),patch.object(c,'pose',return_value=(seed,angle)),patch.object(c,'mus',[a['mu']]),patch.object(c,'offsets',[a['offset']]):
  if pilot is not None:
   import bag_check
   original=bag_check.test
   for sub in (1,2):
    def partial(*args,**kwargs):
     return original(*args[:4],sub,*args[5:],**kwargs)
    try:
     with patch.object(bag_check,'test',partial):
      result=c.task((s,h,d,t))['cases'][0]
     assert result['decision']=='obstructed'
     return []
    except EndHold:pass
   assert len(reports)==2
   return reports
  check=c.task((s,h,d,t))['cases'][0]
 assert len(reports)==2
 assert [x['held'] for x in check['runs']]==[x['held'] for x in a['runs']],(s,h,d,t,i,check['runs'],a['runs'])
 return reports
def sweep(s,hard):
 os.environ.update(TRIAL_SKU=s,BAG=s,BAG_NEW='1',P062_PILLOW='1')
 result={}
 with ProcessPoolExecutor(4) as pool:
  for stage,file in sources(s,hard):
   rows=json.load(open(file))['rows']
   checks=list(pool.map(audit,[(s,hard,stage,r,i) for r in rows for i in range(9)]))
   result[stage]=checks
   print(s,hard,stage,sum(x is not None for x in checks),flush=True)
 c.save(dest/(s+('-new' if hard else '-old')+'-hold.json'),result)
if __name__=='__main__':sweep(sys.argv[1],sys.argv[2]=='new')
