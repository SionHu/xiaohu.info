"""P123 one-hand transfer with a free elastic volume. Run from generator/."""
from run import *
from itertools import permutations,product
import time
import os
chips=os.getenv('BAG')=='p062'
out=sim/'feasibility'/('p062' if chips else 'p123')
mass=.23133 if chips else 2.268
cfg=json.load(open('beef-profile.json'))
shape=(5,3,6)
pts=[];cells=[]
for i,j,k in np.ndindex(shape):
 u=(i-2)/2
 pts.append([u*[.094,.098,.098,.096,.094,.090][k],(j-1)*[.050,.054,.053,.049,.034,.010][k]*(1-.30*u*u),.004+.062*k])
 for perm in permutations(range(3)):
  if min(i,j,k)==0:break
  p=np.array([i,j,k]);tet=[np.ravel_multi_index(p,shape)]
  for a in perm:
   p[a]-=1;tet.append(np.ravel_multi_index(p,shape))
  cells.append(tet)
pts=np.array(pts)
if chips:
 for index,(i,j,k) in enumerate(np.ndindex(shape)):
  u=(i-2)/2
  pts[index]=[u*[.092,.077,.079,.079,.077,.092][k],(j-1)*[.011,.031,.035,.035,.031,.009][k]*(1-.4*u*u),.004+.06744*k]
def make(n,young=4500 if chips else 30000):
 v=cfg['hands'][n]
 root,w,b=hand(n)
 root.find("option").set("integrator","discrete")
 rot=R.from_euler('y',90,degrees=True) if n=='dex1' else R.from_euler('z',90,degrees=True)*R.from_euler('y',v['tilt'],degrees=True)*R.from_euler('x',-90,degrees=True)
 b.set('quat',vec(np.roll(rot.as_quat(),1)))
 for j,row in zip(b.findall('joint'),rot.as_matrix()):j.set('axis',vec(row))
 E.SubElement(w,'geom',name='deck',type='box',size='.5 .28 .015',pos='.10 0 -.015',contype='4',conaffinity='7',friction='.5 .0005 .0001',solref='.004 1')
 flex=E.SubElement(w,'flexcomp',name='bag',type='direct',dim='3',point=vec(pts.flatten()),element=vec(np.array(cells).flatten()),mass=str(mass),radius='.004')
 E.SubElement(flex,'contact',contype='1',conaffinity='6',condim='4',friction='.35 .0005 .0001',selfcollide='none',solref='.004 1')
 E.SubElement(flex,'elasticity',young=str(young),poisson='.3',damping='.004')
 m=mj.MjModel.from_xml_string(E.tostring(root,encoding='unicode'))
 return m,rot
def test(n,mr,mu=.65,offset=0,sub=1,z0=None,debug=False,trace=None):
 m,rot=mr;v=cfg['hands'][n];op=v['open'];cl=v['close']
 m.opt.timestep=.001/sub
 m.geom_friction[m.geom_contype==2,0]=mu
 d=mj.MjData(m)
 start=np.array([0,0,z0 or dict(dex1=.295,dex3=.279,brainco=.29)[n]])-rot.apply(v['center'])
 times=[0,.45,.85,1.3,2.1,2.55,2.95,3.35,3.7]
 keys=np.array([np.r_[start+np.array([x,0,z]),q] for x,z,q in [(0,.11,op),(0,0,op),(0,0,cl),(0,.105,cl),(.24,.105,cl),(.24,.002,cl),(.24,.002,op),(.24,.11,op),(.24,.11,op)]])
 adr=m.actuator_trnid[:,0];d.qpos[m.jnt_qposadr[adr]]=keys[0]
 for j,row in specs[n]['limits'].items():
  if 'mimic' in row:
   rel=row['mimic']
   d.joint(j).qpos[:]=float(rel['offset'])+float(rel['multiplier'])*d.joint(rel['joint']).qpos
 bodies=m.flex_vertbodyid
 d.qpos[m.jnt_qposadr[m.body_jntadr[bodies]+1]]=offset*.001
 mj.mj_forward(m,d)
 assert m.nflex==1 and np.isclose(m.body_mass[bodies].sum(),mass) and not m.nmocap and not np.any(d.contact.dist<-.0001)
 prev=np.array(op);lim=m.jnt_range[adr[3:]]
 speed=np.array([specs[n]['limits'][m.joint(i).name]['velocity'] for i in adr[3:]])
 peak=pen=rate=hold=load=0;frames=[];f=np.zeros(6);W=m.body_mass[bodies]/mass
 for k in range(3701):
  if k%5==0:
   t=k*.001;i=min(7,np.searchsorted(times,t,side='right')-1);a=(t-times[i])/(times[i+1]-times[i]);d.ctrl[:]=keys[i]+a*a*(3-2*a)*(keys[i+1]-keys[i])
   prev=prev+np.clip(np.clip(d.ctrl[3:],*lim.T)-prev,-.005*speed,.005*speed)
   d.ctrl[3:]=prev
  mj.mj_step(m,d,nstep=sub)
  rate=max(rate,np.max(abs(d.qvel[adr[3:]])/speed))
  if k%5:continue
  vertices=d.flexvert_xpos
  center=W@vertices
  if k==350:base=center.copy()
  z=vertices[:,2].min()-.004
  vertical=0;force=0;links=set();contacts=[]
  for j,c in enumerate(d.contact):
   if max(c.flex)<0:continue
   g=max(c.geom)
   if g<0 or m.geom_contype[g]!=2:continue
   mj.mj_contactForce(m,d,j,f)
   vertical+=float((c.frame.reshape(3,3).T@f[:3])[2])*(1 if c.flex[1]>=0 else -1)
   pen=max(pen,-c.dist)
   if f[0]>.01:
    force+=f[0];links.add(int(m.geom_bodyid[g]));contacts.append(c.pos.copy())
  if trace is not None:trace.append((k,vertical,float(z),float(center[2])))
  load=max(load,force)
  if k>=850:peak=max(peak,z)
  if 1300<=k<2100 and len(links)>=2 and z>.02:hold+=1
  if debug and k in (350,450,850,1050,1300,2100,3100,3700):print(k,np.round(center,3),round(z,4),round(vertices[:,2].max(),4),round(force,2),len(links),round(pen,4))
  if sub==1 and k%50==0:frames.append([np.c_[d.xpos[1:min(bodies)],d.xquat[1:min(bodies)]].round(5).tolist(),vertices.round(5).tolist(),np.round(contacts,4).tolist(),round(float(force),1)])
 assert abs(d.time-3.701)<1e-6 and np.isfinite(vertices).all() and not np.any(d.xfrc_applied) and not np.any(d.qfrc_applied)
 err=np.linalg.norm(center[:2]-[.24,0])
 status='overlap' if pen>=.002 else 'placed' if hold>=145 and err<.025 and vertices[:,2].max()>.24 and z<.005 and np.max(abs(d.qvel[-3*len(pts):]))<.1 else 'miss' if peak<.02 else 'slip' if hold<145 else 'unsettled'
 return dict(status=status,lift=round(float(peak*1000),1),error=round(float(err*1000),1),overlap=round(float(pen*1000),2),rate=round(float(rate),4),held=hold,force=round(float(load),1)),frames
if __name__=='__main__':
 n=sys.argv[1];t=time.time();mr=make(n)
 print(test(n,mr,debug=True)[0],time.time()-t)
