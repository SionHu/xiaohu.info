"""Bilateral mirror and passive contact shoes. Lengths are SI unless specified."""
from run import *
from copy import deepcopy
S=np.diag([-1.,1.,1.])
def mirror(root,w,b):
 twin=deepcopy(b)
 for c in twin.iter():
  for k in ['name','mesh']:
   if k in c.attrib:c.set(k,'L_'+c.get(k))
  if 'quat' in c.attrib:
   r=R.from_quat(np.roll(np.fromstring(c.get('quat'),sep=' '),-1))
   c.set('quat',vec(np.roll(R.from_matrix(S@r.as_matrix()@S).as_quat(),1)))
  if 'pos' in c.attrib:c.set('pos',vec(S@np.fromstring(c.get('pos'),sep=' ')))
  if 'fullinertia' in c.attrib:c.set('fullinertia',vec(np.fromstring(c.get('fullinertia'),sep=' ')*[1,1,1,-1,-1,1]))
  if c.tag=='joint':
   # Wrist slides remain aligned with world coordinates.
   sign=1 if c.get('type')=='slide' else -1
   if c.get('name')=='L_a0':sign=-1
   c.set('axis',vec(sign*S@np.fromstring(c.get('axis'),sep=' ')))
 w.append(twin)
 for group in ['asset','actuator','equality']:
  parent=root.find(group)
  for src in list(parent):
   c=deepcopy(src)
   for k in ['name','joint','joint1','joint2']:
    if k in c.attrib:c.set(k,'L_'+c.get(k))
   if group=='asset':
    v=np.fromstring(c.get('vertex'),sep=' ').reshape(-1,3)
    c.set('vertex',vec((v@S).flatten()))
   parent.append(c)

# Link ID, center and width/height in mm in the partially closed grasp frame.
shoes={
 'dex1':[(3,0,-19,5,54,29),(4,0,19,5,54,29)],
 'dex3':[(4,0,-28,7,46,32),(6,29,22,12,33,32),(8,-28,22,12,33,32)],
 'brainco':[(6,-2,-19,1,39,22),(8,-11,22,22,17,25),(10,7,24,16,17,27),(12,25,22,18,17,26),(14,43,16,26,16,23)]}
def mount(root,b,n,v,rot):
 ref=mj.MjModel.from_xml_string(E.tostring(root,encoding='unicode'))
 d=mj.MjData(ref)
 q=.35*np.array(v['open'])+.65*np.array(v['close'])
 d.qpos[ref.jnt_qposadr[ref.actuator_trnid[:,0]]]=np.r_[-rot.apply(v['center']),q]
 init_mimic(n,d,[''])
 mj.mj_forward(ref,d)
 for idx,x,y,z,width,height in shoes[n]:
  parent=b.find(".//body[@name='%s']"%ref.body(idx).name)
  r=d.xmat[idx].reshape(3,3).T
  local=r@(np.array([x,y,z])*.001-d.xpos[idx])
  child=E.SubElement(parent,'body',name='pad_'+str(idx),pos=vec(local),quat=vec(np.roll(R.from_matrix(r).as_quat(),1)))
  E.SubElement(child,'joint',name='spring_'+str(idx),type='slide',axis=vec([0,np.sign(y),0]),range='0 .004',stiffness='1800',damping='6',solreflimit='.004 1')
  E.SubElement(child,'geom',type='box',size=vec(np.array([width,6,height])*.0005),mass=str(width*height*6.6e-6),contype='2',conaffinity='7',condim='4',priority='2',friction='.65 .0005 .00005',solref='.004 1')
def init_mimic(n,d,prefixes):
 for prefix in prefixes:
  for j,row in specs[n]['limits'].items():
   if 'mimic' in row:
    rel=row['mimic']
    d.joint(prefix+j).qpos[:]=float(rel['offset'])+float(rel['multiplier'])*d.joint(prefix+rel['joint']).qpos
