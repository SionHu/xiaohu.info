"""Independent material and press tests. No hand controllers or scoring involved."""
from flex_sweep import c,scale,dest
from strain import Material
import numpy as np, json,xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor
mj=c.mj

def press(job):
 s,sub=job
 src=ET.fromstring(json.load(open(c.out/'web'/f'{s}-dex1-0.json'))['xml'])
 scene=ET.fromstring('<mujoco><worldbody/><actuator><position joint="ram" kp="20000" kv="200" forcerange="-200 200"/></actuator></mujoco>')
 scene.append(src.find('option'))
 w=scene.find('worldbody')
 w.append(src.find('worldbody/geom'))
 H=.318 if s=='p123' else .3452
 ram=ET.SubElement(w,'body',pos=f'0 0 {H+.03}')
 ET.SubElement(ram,'joint',name='ram',axis='0 0 1',type='slide')
 ET.SubElement(ram,'geom',type='box',size='.17 .12 .01',mass='.5',contype='2',conaffinity='7',solref='.004 1')
 w.append(src.find('worldbody/flexcomp'))
 m=mj.MjModel.from_xml_string(ET.tostring(scene,encoding='unicode'))
 if s=='p062':
  from pillow import reinforce
  reinforce(m)
 m.opt.timestep=.001/sub
 d=mj.MjData(m);mj.mj_forward(m,d)
 mat=Material(m,d,scale)
 tet,p,q,inv,base,k=mat.arrays
 def det(x):
  a=x[tet]
  return np.linalg.det((a[:,1:]-a[:,:1]).transpose(0,2,1)@inv)
 # Independent reference on rotation, compression, reflection and a non-affine perturbation.
 for x in [p@c.Rotation.from_rotvec([.2,.4,-.1]).as_matrix()+.1,p*.9,p*[-1,1,1],p+np.random.default_rng(8).normal(0,.0002,p.shape)]:
  q[:]=(x-p).ravel()
  assert abs(mat.f(*mat.args)-det(x).min())<1e-10
  assert np.all(k*base>=0) and np.all(abs(k)>=abs(base))
  if np.allclose(det(x),1):assert np.allclose(k,base)
 q.fill(0);mat.reset()
 assert np.isclose(m.body_mass[m.flex_vertbodyid].sum(),2.268 if s=='p123' else .23133)
 assert np.allclose(m.opt.gravity,[0,0,-9.81])
 measurements=[]
 for j in range(2400*sub):
  t=j*.001/sub
  a=max(0,min(1,(t-.5)/.5,(1.85-t)/.5))
  d.ctrl[0]=-(.020+H*.05)*a*a*(3-2*a)
  mj.mj_step(m,d);mat.tick()
  if j%(5*sub)==0:
   assert np.isclose(det(p+q.reshape(-1,3)).min(),mat.f(*mat.args),atol=1e-9)
   measurements.append((t,np.ptp(d.flexvert_xpos[:,2])+.008,d.qfrc_constraint[0]))
 assert not d.warning.number.any() and mat.low>0 and not d.xfrc_applied.any()
 a=np.array(measurements)
 def segment(t):return a[(a[:,0]>=t)&(a[:,0]<t+.1),1:].mean(axis=0)
 start,_=segment(.38);loaded,force=segment(1.21);end,_=segment(2.28)
 return dict(sku=s,dt_ms=1/sub,start_mm=start*1000,compression_mm=(start-loaded)*1000,
             recovery_error_mm=abs(start-end)*1000,load_N=force,minJ=mat.low)
if __name__=='__main__':
 with ProcessPoolExecutor(4) as pool:
  data=list(pool.map(press,[(s,i) for s in ['p123','p062'] for i in (1,2)]))
 print(data)
 import sys
 if '--verify' in sys.argv:
  for stored,actual in zip(json.load(open(dest/'bench.json')),data,strict=True):
   for k in ('start_mm','compression_mm','recovery_error_mm','minJ','load_N'):
    assert np.isclose(stored[k],actual[k],atol=.02,rtol=.02),(k,stored,actual)
   assert actual['minJ']>0 and actual['recovery_error_mm']<1
 else:c.save(dest/'bench.json',data)
