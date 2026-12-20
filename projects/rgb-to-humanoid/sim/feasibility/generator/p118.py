"""Run from generator using the P123 Python environment. CPU only."""
import canonical as c, run, json, itertools
import numpy as np
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
mj=c.mj
sku='beef-profile'
cfg=json.load(open(sku+'.json'))
def trial(job,shelf=None,probe=None):
 h,twist,g,mu,y,sub=job
 yaw,x,yshift,z,gain,thumb,pitch=twist if isinstance(twist,(tuple,list)) else (twist,0,0,0,1,1,0)
 p,a=c.pose(sku,h,'Top',yaw)
 if pitch:
  tilt=c.Rotation.from_euler('y',pitch,degrees=True)
  a=tuple((tilt*c.Rotation.from_euler('xyz',a,degrees=True)).as_euler('xyz',degrees=True))
  p['entry']=(tilt.apply([0,0,.07])-[0,0,.07]).tolist()
 if probe:
  assert not shelf
  a=tuple(probe['angle'])
  p['entry']=probe['entry']
 if shelf:
  from can_shelf import fixture
  m,rot,p['entry']=fixture(h,a,*shelf)
 else:
  (m,rot),_=c.model(sku,h,0,a)
 j=m.body('item').id
 assert j==m.nbody-1 and m.actuator_forcelimited.all() and not m.nmocap
 assert np.allclose(m.opt.gravity,[0,0,-9.81])
 # Do not accumulate floating point error across cached mass scenarios.
 import copy
 m=copy.copy(m)
 ratio=g/1000/m.body_mass[j]
 m.body_mass[j]=g/1000
 m.body_inertia[j]*=ratio
 m.opt.timestep=.001/sub
 mj.mj_setConst(m,mj.MjData(m))
 shift=p['shift'] if h=='dex1' else c.Rotation.from_euler('z',-90,degrees=True).apply(p['shift'])
 shift=np.asarray(shift)+np.array([x,yshift,z])*.001
 delta=np.subtract(p['close'],p['open'])*gain
 if h!='dex1':delta[:(2 if h=='brainco' else 3)]*=thumb
 close=np.array(p['open'])+delta if gain!=1 or thumb!=1 else p['close']
 if probe:
  shift=np.array(probe['shift'])
  close=probe['close']
 plan=(p['open'],close,np.array(cfg['hands'][h]['center'])-rot.inv().apply(shift))
 limits=[run.specs[h]['limits'][m.joint(i).name] for i in m.actuator_trnid[3:,0]]
 speed=np.array([x['velocity'] for x in limits])
 effort=np.array([x['effort'] for x in limits])
 raw=mj.mj_step
 trace=[]
 contact_map={}
 travel=0.
 anchor=None
 max_link=0.
 total_force=0.
 slip=0.
 lastpoint={}
 pulse=probe.get('pulse',0) if probe else 0
 impulse=0.
 rate=pen=held=deck=peak=share=tilt=drop=high=0
 class Done(Exception):pass
 class Blocked(Exception):pass
 if shelf:
  lid=m.geom('ceiling').id
  def guard(d):
   if any(lid in ct.geom for ct in d.contact):raise Blocked('shelf')
   if any(4 in m.geom_contype[ct.geom] and 2 in m.geom_contype[ct.geom] for ct in d.contact):raise Blocked('deck')
   if d.time==0:
    for i in np.where(m.geom_contype==2)[0]:
     a=m.geom_dataid[i]
     start=m.mesh_vertadr[a]
     pts=m.mesh_vert[start:start+m.mesh_vertnum[a]]@d.geom_xmat[i].reshape(3,3).T+d.geom_xpos[i]
     if pts[:,2].min()<0:raise Blocked('deck')
     if pts[pts[:,1]>=-.06,2].max(initial=0)>=shelf[0]/1000:raise Blocked('shelf')

 def step(m,d,nstep):
  nonlocal rate,pen,held,deck,peak,share,tilt,drop,high,impulse
  if shelf and not d.time:guard(d)
  for _ in range(nstep):
   if pulse:
    force=pulse if 1450<=round(d.time*1000*sub)/sub<1500 else 0
    d.xfrc_applied[j,1]=force
    impulse+=force*m.opt.timestep
   raw(m,d)
   if shelf:guard(d)
   rate=max(rate,float(max(abs(d.qvel[m.jnt_dofadr[m.actuator_trnid[3:,0]]])/speed)))
   assert np.all(abs(d.actuator_force[3:])<=effort*1.000001)
   for ct in d.contact:
    bits=m.geom_contype[ct.geom]
    if 2 in bits:
     pen=max(pen,-1000*float(ct.dist))
     if 4 in bits or m.body('base').id in m.geom_bodyid[ct.geom]:deck=1
 def audit(k,m,d,signals):
  nonlocal held,peak,share,tilt,drop,high,last,max_link,total_force,anchor,travel,slip
  loads={}
  f=np.zeros(6)
  for i,ct in enumerate(d.contact):
   if j not in m.geom_bodyid[ct.geom]:continue
   for u in ct.geom:
    if m.geom_contype[u]!=2:continue
    mj.mj_contactForce(m,d,i,f)
    if f[0]>.01:
     link=m.geom_bodyid[u]
     loads[link]=loads.get(link,0)+float(f[0])
     if probe and k>=1200:
      pt=d.xmat[j].reshape(3,3).T@(ct.pos-d.xpos[j])*1000
      key=m.body(link).name
      v=contact_map.setdefault(key,np.zeros(5))
      v[:3]+=pt*f[0];v[3]+=f[0];v[4]=max(v[4],f[0])
      # Relative tangential speed at the active contact point.
      rel=np.zeros(3)
      for body,sign in [(j,1),(link,-1)]:
       vel=np.empty(6)
       mj.mj_objectVelocity(m,d,mj.mjtObj.mjOBJ_BODY,body,vel,0)
       rel+=sign*(vel[3:]+np.cross(vel[:3],ct.pos-d.xipos[body]))
      slip+=float(f[0]*np.linalg.norm(ct.frame.reshape(3,3)[1:]@rel))
      total_force+=float(f[0])
  if probe:
   max_link=max(max_link,max(loads.values(),default=0))
   if k>=1200:
    local=d.xmat[1].reshape(3,3).T@(d.xpos[j]-d.xpos[1])
    if anchor is None:anchor=local
    travel=max(travel,float(np.linalg.norm(local-anchor)*1000))
  peak=max(peak,sum(loads.values()))
  if k in (800,1000,1200,1500,1895):
   trace.append([k,round(float(d.xpos[j,2]*1000),2),len(loads),round(sum(loads.values()),3)])
  if k>=1200:
   z=float(d.xpos[j,2])
   last=len(loads)>=2 and z>.08
   held+=int(last)
   high=max(high,z)
   drop=max(drop,1000*(high-z))
   tilt=max(tilt,float(np.rad2deg(np.arccos(np.clip(d.xmat[j,8],-1,1)))))
   share+=(max(loads.values())/sum(loads.values()) if loads else 1)/140
  if k==1895:
   assert not d.warning.number.any() and not d.xfrc_applied.any() and not d.qfrc_applied.any() and not d.qfrc_actuator[-6:].any()
 def stop(m,d,nstep):
  step(m,d,nstep)
  if d.time>1.89999:raise Done
 last=False
 try:
  with patch.object(mj,'mj_step',stop):
   run.trial(h,(m,rot),plan,mu,y/1000,substeps=sub,entry=p['entry'],audit=audit)
 except Done:pass
 except Blocked as e:return dict(reason=str(e))
 except ValueError as e:
  if str(e)!='Initial overlap':raise
  return dict(reason='overlap')
 reason='collision' if pen>=2 or deck else 'speed' if rate>1 else 'lost' if held<130 or not last else 'held'
 if probe:
  assert abs(impulse-pulse*.05)<1e-8
  extra=dict(linkPeak=max_link,slip=slip*1000/total_force if total_force else None,travel=travel,
    contacts={k:[*(v[:3]/v[3]).round(3).tolist(),round(float(v[3]/140),4),round(float(v[4]),4)] for k,v in contact_map.items()})
 else:extra={}
 return dict(**extra,trace=trace,reason=reason,held=held,last=last,rate=rate,pen=pen,deck=deck,peak=peak,share=share,tilt=tilt,drop=drop)
if __name__=='__main__':
 c.approved(sku)
 with ProcessPoolExecutor(6) as pool:
  jobs=list(itertools.product(c.hands,c.twists,cfg['masses_g'],[(.25,-6),(.25,6),(.55,-6),(.55,6)], [1]))
  def batch(jobs):
   return [[*job,r] for job,r in zip(jobs,pool.map(trial,jobs),strict=True)]
  search=batch([(h,t,g,u,y,s) for h,t,g,(u,y),s in jobs])
  def rank(h,t):
   rows=[r for n,a,*_,r in search if n==h and a==t]
   costs=[r['peak']+10*r['share']+r['tilt']+r['drop'] if 'peak' in r else 1000 for r in rows]
   return (sum(r['reason']=='held' for r in rows),-max(costs)-np.mean(costs))
  selected={h:max(c.twists,key=lambda t:rank(h,t)) for h in c.hands}
  print(selected,flush=True)
  tests=batch([(h,t,g,u,y,s) for h in c.hands for t in sorted({0,selected[h]}) for g,u,y,s in itertools.product(cfg['masses_g'],c.mus,c.offsets,[1,2])])
  c.save(c.folder/'p118.json',dict(search=search,selected=selected,tests=tests))
