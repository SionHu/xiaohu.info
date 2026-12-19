"""Small FK fixture for edited targets. Its axes and contacts use the same top-oriented hand as the native fit."""
from contact_plans import *
output={}
for n in tips:
 m,r,adr,anchors,fk=kinematics(n)
 v=cfg[n]
 d=mj.MjData(m);d.qpos[:3]=-r.apply(v['center']);d.qpos[adr]=.35*np.array(v['open'])+.65*np.array(v['close'])
 init_mimic(n,d,['']);mj.mj_kinematics(m,d)
 pad={i:np.array([x,y-3*np.sign(y),z])*.001 for i,x,y,z,*_ in shoes[n]}
 patch=[((pad[i]-d.xpos[i])@d.xmat[i].reshape(3,3)).tolist() for i in tips[n]]
 mimic=[]
 for j,l in specs[n]['limits'].items():
  if 'mimic' in l:
   a=l['mimic'];mimic.append([m.joint(j).id,m.joint(a['joint']).id,float(a['multiplier']),float(a['offset'])])
 output[n]=dict(ids=tips[n],anchors=anchors.tolist(),pads=patch,mimic=mimic,origin=d.qpos[:3].tolist(),close=v['close'])
(dest/'contacts.json').write_text(json.dumps(output,indent=1))
