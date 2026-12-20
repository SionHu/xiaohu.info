"""P123 stationary lift. A 200 Hz controller issues bounded joint commands only."""
import os
os.environ.update(TRIAL_SKU='p123',BAG='p123',BAG_NEW='1',P062_PILLOW='1')
from flex_sweep import c,scale,dest
from strain import Material
from refit import candidate
from bag_tools import init_mimic
from run import specs
from orientation import centers
import numpy as np
import json
mj=c.mj
sku='p123'
def ease(t):
 t=max(0.,min(1.,t))
 return t*t*(3-2*t)
def seed(h,i):
 p,_,d,t=candidate(sku,h,i)
 return dict(hand=h,direction=d,twist=t,shift=p['shift'],close=p['close'])
def baseline(h):
 return seed(h,next(r['index'] for r in json.load(open(dest/'p123-selected.json'))['rows'] if r['hand']==h))
def setup(p):
 h=p['hand']
 plan,angle=c.pose(sku,h,p['direction'],p['twist'])
 (m,rot),_=c.model(sku,h,0,angle)
 assert m.nflex==1 and m.actuator_forcelimited.all() and not m.nmocap
 assert np.isclose(m.body_mass[m.flex_vertbodyid].sum(),2.268)
 assert np.allclose(m.opt.gravity,[0,0,-9.81]) and all(t==mj.mjtEq.mjEQ_JOINT for t in m.eq_type)
 center=np.array(centers[h])-rot.inv().apply(p['shift'])
 target=np.array([.057 if h=='dex1' else .052,0,.245])-rot.apply(center)
 entry=np.array(plan['entry'])+[0,0,.11]
 return m,target,entry,np.array(plan['open']),np.array(p['close'])
def fail(r):
 if 'blocked' in r:return 'blocked'
 if r['minJ']<=0:return 'inversion'
 if r['speed']>1:return 'speed'
 if r['pen']>=2 or r['deck']:return 'collision'
 if r['held']<145:return 'short'
 if not r['last']:return 'lost'
 return 'held'
def evaluate(p,mu,offset,sub,control=None,record=False):
 h=p['hand']
 m,target,entry,op,cl=setup(p)
 m.opt.timestep=.001/sub
 m.geom_friction[m.geom_contype==2,0]=mu
 d=mj.MjData(m)
 width=m.nu//2
 adr=m.actuator_trnid[:,0]
 fingers=np.flatnonzero(np.arange(m.nu)%width>=3)
 axes=np.array([[1.,1.,1.],[-1.,1.,1.]])
 cmd=d.ctrl.reshape(2,width)
 cmd[:,:3]=(target+entry)*axes
 cmd[:,3:]=op
 d.qpos[m.jnt_qposadr[adr]]=d.ctrl
 init_mimic(h,d,['','L_'])
 bodies=m.flex_vertbodyid
 d.qpos[m.jnt_qposadr[m.body_jntadr[bodies]+1]]=offset*.001
 mj.mj_forward(m,d)
 if np.any(d.geom_xpos[m.geom_contype==2,2]<0) or np.any(d.contact.dist<-.0001):return dict(blocked=True)
 lim=m.jnt_range[adr[fingers]]
 limits=np.array([specs[h]['limits'][m.joint(i).name.removeprefix('L_')]['velocity'] for i in adr[fingers]])
 idx=m.jnt_dofadr[adr[fingers]]
 prev=d.ctrl[fingers].copy()
 ids=np.arange(1,min(bodies))
 assert np.allclose(d.xpos[ids[:len(ids)//2]]*[-1,1,1],d.xpos[ids[len(ids)//2:]])
 left=np.array([int(m.body(i).name.startswith('L_')) for i in range(m.nbody)])
 assert np.all(left[ids[:len(ids)//2]]==0) and np.all(left[ids[len(ids)//2:]]==1)
 f=np.zeros(6);mat=Material(m,d,scale)
 try:
  updates=0
  correction=0.
  held=0;pen=rate=peak_force=peak_lift=0.;deck=False
  trigger=None;reserve=0.;max_delay=0.;first=[None,None];samples=[]
  contacts=[];load=[0.,0.];peak_ms=0;shear=0.;loads=[0.,0.];closing=None
  for tick in range(2100*sub):
   ms=tick/sub
   if tick%(5*sub)==0:
    # Use the last measured normal loads. One-sided contact slows the pair
    # together to keep the commanded grip center symmetric.
    progress=ease(ms/450)
    if control and trigger is None and ms<450 and max(load)>=control['threshold']:
     trigger=ms
     reserve=1-ease((ms-5)/450)
    delay=0.
    if trigger is not None:
     delay=control['brake']*max(0.,reserve-(1-progress))*(1-ease((ms-450)/control['recover']))
     max_delay=max(max_delay,delay*.11)
    cmd[:,:3]=(target+(1-progress+delay)*entry)*axes
    cmd[:,2]+=.105*ease((ms-850)/450)
    closure=ease((ms-450)/400)
    # Late contact in a top pinch can occur after the wrist has stopped.
    if control and trigger is None and 450<=ms<800 and max(load)>=control['threshold']:
     trigger=ms
     closing=ease((ms-455)/400)
     reserve=0.
    if closing is not None:
     closure-=control['brake']*(closure-closing)*(1-ease((ms-trigger)/(850-trigger)))
    cmd[:,3:]=op+closure*(cl-op)
    if ms>=850 and control and 'damping' in control:
     # Virtual viscous damping through existing position actuators.
     # Read measured velocity every 5 ms. Apply independent signed
     # corrections, bounded to 5 ms of travel, around the frozen grip.
     velocity=d.qvel[idx]
     trim=np.clip(control['damping']*velocity,-.005*limits,.005*limits)
     d.ctrl[fingers]=np.clip(d.ctrl[fingers],*lim.T)-trim
     updates+=1
     correction=max(correction,float(np.max(abs(trim)/limits)))
    prev=prev+np.clip(np.clip(d.ctrl[fingers],*lim.T)-prev,-.005*limits,.005*limits)
    d.ctrl[fingers]=prev
   mj.mj_step(m,d);mat.tick()
   ratio=float(np.max(abs(d.qvel[idx])/limits))
   if ratio>rate:rate=ratio;peak_ms=ms
   # Check penetration at each integration tick. Sample contact forces at 200 Hz.
   sample=tick%(5*sub)==0
   if sample:load=[0.,0.];contacts=[]
   for j,ct in enumerate(d.contact):
    g,b=ct.geom
    if g<0 or m.geom_contype[g]!=2:g,b=b,g
    if g<0 or m.geom_contype[g]!=2:continue
    if b>=0 and m.geom_contype[b]==4:deck=True
    pen=max(pen,-float(ct.dist)*1000)
    if not sample or max(ct.flex)<0:continue
    mj.mj_contactForce(m,d,j,f)
    if f[0]>.01:
     side=left[m.geom_bodyid[g]]
     load[side]+=float(f[0])
     if ms>=1300 and f[0]>1:
      shear=max(shear,float(np.linalg.norm(f[1:3])/f[0]))
     if first[side] is None:first[side]=ms
     if record:contacts.append(ct.pos.round(5).tolist())
   if not sample:continue
   lift=float(np.min(d.flexvert_xpos[:,2])*1000-4)
   peak_lift=max(peak_lift,lift)
   peak_force=max(peak_force,*load)
   last=bool(min(load)>.01 and lift>20)
   if ms>=1300:
    held+=int(last)
    for j in range(2):loads[j]+=load[j]/160
   if record and (ms%50==0 or ms==2095):
    samples.append([int(ms),np.c_[d.xpos[ids],d.xquat[ids]].round(6).tolist(),d.flexvert_xpos.round(6).tolist(),contacts,[round(x,2) for x in load],round(lift,2)])
  assert not d.warning.number.any() and np.isfinite(d.qpos).all() and abs(d.time-2.1)<1e-6
  assert not d.xfrc_applied.any() and not d.qfrc_applied.any() and not d.qfrc_actuator[-3*m.nflexvert:].any()
  assert np.allclose(cmd[:,:2],target[:2]*axes[:,:2])
  res=dict(held=held,last=last,pen=pen,deck=deck,speed=rate,peakMs=peak_ms,minJ=mat.low,
    trigger=trigger,shear=shear,loads=loads,delayMm=max_delay*1000,first=first,peakN=peak_force,lift=peak_lift)
  if updates:res.update(updates=updates,trimMs=1000*correction)
  if record:res['frames']=samples
  return res
 finally:mat.reset()
