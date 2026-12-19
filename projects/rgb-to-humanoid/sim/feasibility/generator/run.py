import trimesh
import mujoco as mj,numpy as np,xml.etree.ElementTree as E,json,sys
from pathlib import Path
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation as R
sim=Path(__file__).resolve().parents[2]
def vec(a):return ' '.join(map(str,a))
specs=json.loads((sim/'feasibility/hands.json').read_text())
def link_dynamics(c,links):
 # Combine fixed tips and palm via the parallel axis theorem.
 mass=sum(l['mass'] for l in links)
 com=sum(l['mass']*np.array(l['com'])[:3,3] for l in links)/mass
 tensor=np.zeros((3,3))
 for l in links:
  t=np.array(l['com']);a=t[:3,:3];d=t[:3,3]-com
  tensor+=a@np.array(l['inertia'])@a.T+l['mass']*((d@d)*np.eye(3)-np.outer(d,d))
 inertia=c.find('inertial');inertia.attrib=dict(mass=str(mass),pos=vec(com),fullinertia=vec(tensor[[0,1,2,0,0,1],[0,1,2,1,2,2]]))
def hand(name):
 src=E.parse(sim/('scene.xml' if name=='dex3' else name+'.xml'))
 b=src.find(".//body[@name='right_wrist_yaw_link']")
 for tag in ['joint','inertial']:
  b.remove(b.find(tag))
 b.attrib=dict(name='wrist')
 root=E.fromstring('<mujoco><compiler angle="radian"/><option timestep=".001" integrator="implicitfast" cone="elliptic" impratio="10" iterations="60"/><asset/><worldbody/><actuator/><equality/></mujoco>')
 w=root.find('worldbody');w.append(b)
 E.SubElement(b,'inertial',pos='0 0 0',mass='1',diaginertia='.01 .01 .01')
 for i in range(3):E.SubElement(b,'joint',type='slide',axis=vec(np.eye(3)[i]),name='a'+str(i))
 for c in b.iter('body'):
  for g in c.findall('geom'):c.remove(g)
  links=[v for v in specs[name]['links'] if v['body']==c.get('name')]
  link_dynamics(c,links)
  for link in links:
   file=link['file'];key=link['name']
   t=trimesh.load(sim/'meshes'/file,process=False)
   t.apply_transform(np.array(link['pose']))
   parts=[t]
   if file=='right_hand_thumb_1_link.STL':
    # Unitree g1_29dof_with_hand.xml uses this box at the thumb hinge.
    parts=[trimesh.creation.box([.02,.03,.02]).apply_translation([-.001,.032,0])]
   if file=='right_base_link.STL':
    parts=[]
    for lo in np.arange(-.02,.1,.01):
     section=t.slice_plane([0,0,lo],[0,0,1]).slice_plane([0,0,lo+.01],[0,0,-1])
     if len(section.vertices)>3:parts.append(section)
   if 'Dex1_finger' in file:
    # Separate interleaving carriage rails before taking convex hulls.
    t.merge_vertices()
    pieces=t.split(only_watertight=False)
    parts=[part for part in pieces if part.bounds[1,0]<.07]
    t=trimesh.util.concatenate([part for part in pieces if part.bounds[1,0]>=.07])
    for lo,hi in zip([0,.070,.098,.119,.134],[.070,.098,.119,.134,.155]):
     parts.append(t.slice_plane([lo,0,0],[1,0,0]).slice_plane([hi,0,0],[-1,0,0]))
   for i,t in enumerate(parts):
    k=key+'_'+str(i)
    v=t.vertices[ConvexHull(t.vertices).vertices]
    E.SubElement(root.find('asset'),'mesh',name=k,vertex=vec(v.round(7).flatten()))
    E.SubElement(c,'geom',type='mesh',mesh=k,mass='0',contype='2',conaffinity='7',solref='.004 1',condim='4',priority='2',friction='.65 .0005 .00005')
 for j in b.findall('joint')+[a for a in b.iter('joint') if not a.get('name').startswith('a')]:
  k=j.get('name');slide=k.startswith('a');jaw=name=='dex1'
  if not slide:
   spec=specs[name]['limits'][k]
   j.set('range',vec([spec['lower'],spec['upper']]))
   j.set('actuatorfrcrange',vec([-spec['effort'],spec['effort']]))
   j.set('armature','.0003');j.set('damping','.06')
   if 'mimic' in spec:
    mimic=spec['mimic']
    E.SubElement(root.find('equality'),'joint',joint1=k,joint2=mimic['joint'],polycoef=mimic['offset']+' '+mimic['multiplier']+' 0 0 0',solref='.003 1');continue
  E.SubElement(root.find('actuator'),'position',joint=k,kp='50000' if slide else '1300' if jaw else '3',kv='500' if slide else '17' if jaw else '.08',forcerange='-200 200' if slide else j.get('actuatorfrcrange'))
 return root,w,b
def build(n,r=.034,h=.036,mass=.09,tilt=0,profile=False):
 root,w,b=hand(n)
 rot=R.from_euler('y',90,degrees=True) if n=='dex1' else R.from_euler("y",tilt,degrees=True)*R.from_euler('x',-90,degrees=True)
 if profile=='tray' and n=='dex1':rot=R.from_euler('z',90,degrees=True)*rot
 # slide axes expressed locally
 b.set('quat',vec(np.roll(rot.as_quat(),1)))
 for j,v in zip(b.findall('joint'),rot.as_matrix()): j.set('axis',vec(v))
 E.SubElement(w,'geom',name='deck',type='box',size='.40 .25 .012',pos='.09 0 -.012',contype='4',conaffinity='3',friction='.5 .001 .0001',solref='.004 1')
 for i,x in enumerate([.18,0]):
  c=E.SubElement(w,'body',name=['base','item'][i],pos=vec([x,0,h/2]))
  E.SubElement(c,'freejoint')
  if profile=='tray':
   from tray import attach
   attach(root,c,['lower','upper'][i],mass)
   continue
  if profile:
   from can_profile import compound
   compound(c,r,h,mass,['lower','upper'][i])
   continue
  E.SubElement(c,'geom',name=['lower','upper'][i],type='cylinder',size=vec([r,h/2]),mass=str(mass),friction='.35 .0005 .0001',solref='.004 1',condim='4',contype='1',conaffinity='7')
 return mj.MjModel.from_xml_string(E.tostring(root,encoding='unicode')),rot
plans={'dex1':([.0245]*2,[-.008]*2,[.172,0,0]),'dex3':([0,-.08,-.08,.55,.64,.55,.64],[0,-.48,-.55,1.02,.85,1.02,.85],[.128,.077,0]),'brainco':([1.5,.04]+[.3]*4,[1.5,.8]+[.88]*4,[.137,.075,0])}
def trial(n,model,plan=None,mu=.65,off=0,save=False,verbose=False,adaptive=False,observed=None,feedback=None,audit=None,substeps=1,entry=None):
 m,rot=model;d=mj.MjData(m);op,cl,center=plan or plans[n];h=m.body('item').pos[2]*2
 m.geom_friction[m.geom_contype==2,0]=mu
 z=np.array([0,0,1]);x=np.array([1,0,0]);start=z*h/2-rot.apply(center)
 times=[0,.45,.8,1.2,1.9,2.25,2.55,2.9,3.5]
 keys=np.array([np.r_[start+z*dz+x*dx,q] for dz,dx,q in [(.07,0,op),(0,0,op),(0,0,cl),(.105,0,cl),(.105,.18,cl),(h+.002,.18,cl),(h+.002,.18,op),(.105,.18,op),(.105,.18,op)]])
 if entry is not None:keys[0,:3]+=entry
 d.qpos[m.jnt_qposadr[m.actuator_trnid[:,0]]]=keys[0]
 for j,row in specs[n]['limits'].items():
  if 'mimic' in row:
   rel=row['mimic']
   d.joint(j).qpos[:]=float(rel['offset'])+float(rel['multiplier'])*d.joint(rel['joint']).qpos
 d.qpos[-6]=off; mj.mj_forward(m,d)
 if np.any(d.contact.dist<-.0001):raise ValueError('Initial overlap')
 if observed is not None:
  assert not adaptive
  pickup,target=observed
  keys[1:4,:2]+=pickup
  keys[4:,:2]+=target-[.18,0]
 elif adaptive:
  # Sense once before approach. Move only the wrist targets, never the can.
  # Key 0 (home) and the final target stay identical to the fixed experiment.
  pickup=d.body('item').xpos[:2].copy()
  target=d.body('base').xpos[:2].copy()
  keys[1:4,:2]+=pickup
  keys[4:,:2]+=target-[.18,0]
 # Rate-limit the setpoints, including reflex commands. Contact can backdrive joints.
 lim=m.jnt_range[m.actuator_trnid[3:,0]]
 speed=np.array([specs[n]['limits'][m.joint(i).name]['velocity'] for i in m.actuator_trnid[3:,0]])
 previous=np.array(op,dtype=float);peakTorque=np.zeros(len(speed));peakRate=np.zeros(len(speed))
 frames=[];peak=held=pen=deck=0; forces=np.zeros(6);hit=0;bits=m.geom_contype
 for k in range(3501):
  if k%5==0:
   t=k*.001;i=min(7,np.searchsorted(times,t,side='right')-1);a=(t-times[i])/(times[i+1]-times[i]);d.ctrl[:]=keys[i]+a*a*(3-2*a)*(keys[i+1]-keys[i])
   if feedback is not None:
    assert n=='brainco'
    d.ctrl[4:]+=feedback.command(k)
   target=np.clip(d.ctrl[3:],*lim.T)
   previous=previous+np.clip(target-previous,-.005*speed,.005*speed)
   d.ctrl[3:]=previous
  mj.mj_step(m,d,nstep=substeps)
  peakTorque=np.maximum(peakTorque,np.abs(d.actuator_force[3:]))
  peakRate=np.maximum(peakRate,np.abs(d.qvel[m.actuator_trnid[3:,0]]))
  if k%5:continue
  p=d.xpos[-1];peak=max(peak,p[2]-h/2);contacts=[];nf=0;links=set();signals=[]
  for j,c in enumerate(d.contact):
   u,v=c.geom
   if 2 not in (bits[u],bits[v]):continue
   pen=max(pen,-c.dist)
   if 4 in (bits[u],bits[v]):deck+=1
   if m.geom_bodyid[u]==m.nbody-1 or m.geom_bodyid[v]==m.nbody-1:
    mj.mj_contactForce(m,d,j,forces);nf+=forces[0]
    if forces[0]>.1:
     row=c.efc_address
     signals.append((float(forces[0]),np.linalg.norm(forces[1:3]),np.linalg.norm(d.efc_vel[row+1:row+3])))
    if forces[0]>.01:contacts.append(c.pos.copy());links.add(m.geom_bodyid[u if bits[u]==2 else v])
  if feedback is not None:feedback.observe(k,signals)
  if audit is not None:audit(k,m,d,signals)
  if 1200<=k<1900 and len(links)>=2 and p[2]>.08:held+=1
  if verbose and k in [450,800,1200,1900,2250,3500]:print(k,(p*1000).round(1),len(contacts),round(nf,2),round(pen*1000,2),deck)
  if save and k%40==0:frames.append([np.round(np.c_[d.xpos[1:],d.xquat[1:]],6).tolist(),np.round(contacts,5).tolist(),round(nf,2)])
 a,b=d.xpos[-2:];err=np.linalg.norm((b-a)[:2]);stable=abs(b[2]-1.5*h)<.002 and err<.008 and np.linalg.norm(a[:2]-[.18,0])<.008 and min(d.xmat[-2:,8])>.99 and np.linalg.norm(d.qvel[-12:])<.1
 if mj.mj_name2id(m,mj.mjtObj.mjOBJ_GEOM,'upperbridge')>=0:
  # Relative tray alignment and shelf orientation within ten degrees.
  stable=stable and min(abs(d.xmat[-2:,0]))>np.cos(np.deg2rad(10)) and abs(d.xmat[-2,:3]@d.xmat[-1,:3])>np.cos(np.deg2rad(10))
 status='stack' if stable and held>=130 and pen<.002 and not deck else 'collision' if pen>=.002 or deck else 'unsettled' if held>=130 else 'slip' if peak>.02 else 'miss'
 return dict(status=status,lift=round(float(peak)*1000,1),error=round(float(err)*1000,1),penetration=round(float(pen)*1000,2),held=held,deck=deck,peakEffort=peakTorque.round(6).tolist(),peakRate=peakRate.round(6).tolist()),frames
