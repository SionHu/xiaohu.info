"""Audit unchanged model parameters, coverage, and saved discovery rollouts."""
from discover import *
from collections import Counter
def verify_models():
 for n in hands:
  m,rot=make(n)
  for side in (-1,1):
   a,turn=make(n,side=side)
   for k in ['geom_friction','geom_condim','geom_solref','geom_solimp','geom_conaffinity','geom_contype','geom_size','geom_pos','body_mass','body_inertia','body_pos','flex_stiffness','flex_damping','flex_friction','flex_solref','flex_solimp','jnt_range','jnt_stiffness','dof_damping','actuator_forcerange','actuator_gainprm','actuator_biasprm','actuator_ctrlrange']:
    assert np.allclose(getattr(m,k),getattr(a,k)),(n,k)
   assert np.allclose(a.jnt_axis[:3]@turn.as_matrix().T,np.eye(3))
   assert np.allclose(a.jnt_axis[3:],m.jnt_axis[3:])
   assert np.allclose(a.opt.gravity,m.opt.gravity)
  print(n,'unchanged')
def audit():
 data=json.loads((directory/'map.json').read_text())
 assert data['sites']==sites and data['points']==pts.tolist()
 cases=data['cases']
 assert len(cases)==270 and len({(c['hand'],c['site'],c['mu'],c['offset']) for c in cases})==270
 rig=json.loads((out/'rig.json').read_text())
 for i,c in enumerate(cases):
  assert c['id']==i
  frames=json.loads((directory/f'{i}.json').read_text())
  assert len(frames)==75
  for links,v,contacts,force,pads in frames:
   assert len(links)==rig[c['hand']]['links'] and len(pads)==len(rig[c['hand']]['pads'])
   assert len(v)==90 and force<=c['force']
  minimum=(volumes(np.array([f[1] for f in frames]))/volumes(pts[None])).min()
  assert round(float(minimum),6)==c['minSignedVolumeRatio']
  expected='Mesh inversion' if minimum<=0 else 'Joint speed above limit' if max(c['rate'],c['repeatRate'])>1 else 'Timestep disagreement' if c['status']!=c['repeat'] else ''
  assert c['flag']==expected and c['decision']==('review' if expected else c['status'])
  assert c['lifted']==(not expected and min(c['lift'],c['repeatLift'])>=20)
 for n in hands:
  rows=[c for c in cases if c['hand']==n]
  print(n,sum(c['lifted'] for c in rows),Counter(c['decision'] for c in rows),Counter(c['flag'] for c in rows))
  print([(c['region'],c['mu'],c['offset'],c['id']) for c in rows if c['decision']=='placed'])
if __name__=='__main__':
 verify_models()
 if (directory/'map.json').exists():audit()
