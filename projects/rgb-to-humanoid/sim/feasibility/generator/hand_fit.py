"""Hand-only FK and contact points from the benchmark collision meshes."""
from packaged import *
tips={'dex1':[3,4],'dex3':[4,8,6],'brainco':[6,8,10,12,14]}
@lru_cache(None)
def kinematics(n):
 m,r=make('p046',n,0);d=mj.MjData(m);v=cfg[n]
 adr=m.actuator_trnid[3:,0]
 def forward(q):
  d.qpos[adr]=q
  init_mimic(n,d,[''])
  mj.mj_kinematics(m,d)
  return d
 d.qpos[:3]=-r.apply(v['center'])
 forward(v['close']);mj.mj_forward(m,d)
 anchors=[]
 for idx,i in enumerate(tips[n]):
  a=[]
  for g in np.flatnonzero(m.geom_bodyid==i):
   s=m.mesh(m.geom_dataid[g]);a.extend(m.mesh_vert[s.vertadr[0]:s.vertadr[0]+s.vertnum[0]]@d.geom_xmat[g].reshape(3,3).T+d.geom_xpos[g])
  a=np.array(a);side=1 if idx==0 else -1
  if n=="dex1":a=a[a[:,2]<.015]
  # Contact patch on inward-facing distal pad, in link coordinates.
  score=side*a[:,1]-.5*a[:,2]-.3*abs(a[:,0]-d.xpos[i,0])
  xyz=a[score>=score.max()-.003].mean(0)
  anchors.append((xyz-d.xpos[i])@d.xmat[i].reshape(3,3))
 def fk(q):
  forward(q)
  return (d.xpos[tips[n]]+np.einsum('ijk,ik->ij',d.xmat[tips[n]].reshape(-1,3,3),anchors)).copy()
 return m,r,adr,np.array(anchors),fk
