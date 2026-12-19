"""Compare compiled model properties without touching the trial dataset."""
import p123 as p
from p123 import np, mj, cfg
def validate(n):
 p.variant=False
 a,_=p.make(n)
 p.variant=True
 b,_=p.make(n)
 for key in ('integrator','timestep','iterations','gravity','impratio','cone','tolerance'):
  np.testing.assert_equal(getattr(a.opt,key),getattr(b.opt,key))
 for key in ('flex_vert','flex_elem','flex_radius','flex_friction','flex_solref','flex_solimp','flex_contype','flex_conaffinity','flex_stiffness','flex_damping'):
  np.testing.assert_allclose(getattr(a,key),getattr(b,key))
 np.testing.assert_allclose(a.body_mass[a.flex_vertbodyid],b.body_mass[b.flex_vertbodyid])
 for start in ([0] if p.chips else [0,a.nu]):
  for key in ('actuator_forcerange','actuator_forcelimited','actuator_gainprm','actuator_biasprm'):
   np.testing.assert_allclose(getattr(a,key),getattr(b,key)[start:start+a.nu])
  for key in ('jnt_range','jnt_actfrcrange','jnt_limited'):
   np.testing.assert_allclose(getattr(a,key)[a.actuator_trnid[:,0]],getattr(b,key)[b.actuator_trnid[start:start+a.nu,0]])
 assert b.nu==a.nu*(1 if p.chips else 2)
 for key in ('geom_solref','geom_solimp','geom_friction','geom_priority','geom_condim','geom_conaffinity'):
  original=getattr(a,key)[a.geom_contype==2]
  changed=getattr(b,key)[b.geom_contype==2]
  assert np.allclose(original,original[0]) and np.allclose(changed,original[0])
 for i in range(1,min(a.flex_vertbodyid)):
  j=b.body(a.body(i).name).id
  assert np.isclose(a.body_mass[i],b.body_mass[j])
  if not p.chips:
   assert np.isclose(a.body_mass[i],b.body('L_'+a.body(i).name).mass[0])
 assert b.neq==a.neq*(1 if p.chips else 2)
 assert not b.nmocap
 print(n,'verified',b.nu,'actuators')
if __name__=='__main__':
 for n in cfg['hands']:validate(n)
