"""P118 original hands, geometric screening in can coordinates."""
import os
for key in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','VECLIB_MAXIMUM_THREADS']:os.environ[key]='1'
from p118 import *
from pathlib import Path
import trimesh
from bag_tools import init_mimic
R=c.Rotation
root=c.folder/'atlas'
dirs=trimesh.creation.icosphere(subdivisions=1).vertices
assert len(dirs)==42
bands=[-17.415,0.,17.415]
depths=[-10,-5,0,5,10]
tips={'dex1':[3,4],'dex3':[4,6,8],'brainco':[6,8,10,12,14]}
def orientation(i,yaw):
 d=dirs[i]
 z=np.array([0,0,1])
 base=R.from_euler('x',180,degrees=True) if d[2]<-.9999 else R.from_quat(np.r_[np.cross(z,d),1+d[2]])
 return R.from_rotvec(d*np.deg2rad(yaw))*base
def ref(h):
 p,a=c.pose(sku,h,'Top',0)
 (m,r),_=c.model(sku,h,0,a)
 shift=np.array(p['shift']) if h=='dex1' else R.from_euler('z',-90,degrees=True).apply(p['shift'])
 op=np.array(p['open'])
 hi=m.jnt_range[m.actuator_trnid[3:,0]]
 rng=np.random.default_rng(1180)
 factors=np.vstack([np.ones(len(op)),np.full(len(op),1.2),rng.uniform(.77,1.47,(6,len(op)))])
 return p,m,r,shift,np.clip(op+(p['close']-op)*factors,*hi.T)
def points(h,q):
 p,m,r,shift,_=ref(h)
 d=mj.MjData(m)
 d.qpos[m.jnt_qposadr[m.actuator_trnid[:,0]]]=np.r_[-r.apply(cfg['hands'][h]['center']),q]
 init_mimic(h,d,[''])
 mj.mj_forward(m,d)
 by={}
 for i in np.flatnonzero(m.geom_contype==2):
  k=m.geom_dataid[i];assert k>=0
  start=m.mesh_vertadr[k]
  v=m.mesh_vert[start:start+m.mesh_vertnum[k]]@d.geom_xmat[i].reshape(3,3).T+d.geom_xpos[i]
  by.setdefault(m.geom_bodyid[i],[]).extend(v*1000)
 return np.vstack(list(by.values())),np.vstack([np.mean(by[b],0) for b in tips[h]])
def geometry(h):
 p,m,r,shift,cl=ref(h)
 full,_=points(h,p['open'])
 closed=[points(h,q) for q in cl]
 # Convex support extrema are sufficient for plane clearance.
 from scipy.spatial import ConvexHull
 full=full[ConvexHull(full).vertices]
 verts=[v[ConvexHull(v).vertices] for v,t in closed]
 tips_xyz=np.stack([t for v,t in closed])
 rows=[]
 for i,d in enumerate(dirs):
  for yaw in range(-180,180,30):
   mat=orientation(i,yaw).as_matrix()
   low=(full@mat[2]).min()+min(0,d[2]*70)
   end=np.array([(v@mat[2]).min() for v in verts])
   axis=mat@np.array([0,1,0])
   rad=axis[:2]/max(np.linalg.norm(axis[:2]),1e-9)
   if np.linalg.norm(rad)<.5:rad=np.array([1.,0.])
   for band,z in enumerate(bands):
    radius=31.35 if band==1 else 33.02
    targets=np.array([np.r_[s*radius*rad,z] for s in [-1,1]])
    for depth in depths:
     delta=shift*1000+[0,0,z]+depth*d
     xyz=tips_xyz@mat.T+delta
     dist=np.linalg.norm(xyz[:,:,None,:]-targets,axis=-1)
     loss=np.minimum(dist[:,0,0]+dist[:,1:,1].min(1),dist[:,0,1]+dist[:,1:,0].min(1))
     for j in range(8):
      # Negative open clearance is a geometric obstruction, closed
      # clearance is a penalty only since contact limits actual travel.
      margin=low+delta[2]+18.415
      score=loss[j]+max(0,-end[j]-delta[2]-18.415)*2
      rows.append([i,yaw,band,depth,j,round(float(margin),4),round(float(score),4)])
 assert len(rows)==60480
 c.save(root/(h+'-grid.json'),rows)
 print(h,sum(x[5]>=0 for x in rows),len(set(x[0] for x in rows if x[5]>=0)),flush=True)
if __name__=='__main__':
 root.mkdir(exist_ok=True)
 c.approved(sku)
 for h in c.hands:geometry(h)

def command(h,row):
 i,yaw,band,depth,j=row[:5]
 p,m,r,shift,cl=ref(h)
 turn=orientation(i,yaw)
 return dict(angle=turn.as_euler('xyz',degrees=True).tolist(),entry=(.07*dirs[i]-[0,0,.07]).tolist(),
  shift=(shift+.001*(depth*dirs[i]+[0,0,bands[band]])).tolist(),close=cl[j].tolist(),
  open=p['open'],direction=dirs[i].tolist(),grid=row[:5])
def sample(h):
 grid=json.load(open(root/(h+'-grid.json')))
 viable=sorted([a for a in grid if a[5]>=0],key=lambda a:a[-1])
 out=[]
 def add(keys,n):
  seen=set()
  for a in viable:
   k=tuple(a[j] for j in keys)
   if k in seen or a in out:continue
   seen.add(k);out.append(a)
   if len(out)==n:break
 add([0,2],64)
 # Include all twelve top wrist rotations at center and near the crown.
 top=int(np.argmax(dirs[:,2]))
 for a in viable:
  if a[0]==top and a[3]==0 and a[4] in (0,1) and a[2] in (1,2) and a not in out:out.append(a)
 add([0,1,2],256)
 rng=np.random.default_rng(118)
 for k in rng.permutation(len(viable)):
  if len(out)>=384:break
  if viable[k] not in out:out.append(viable[k])
 return [command(h,r) for r in out]
nominal=[95.25,.35,0,0]
def evaluate(args):
 h,p,(g,mu,y,pulse),sub=args
 return trial((h,0,g,mu,y,sub),probe=dict(p,pulse=pulse))
def score(r):
 if 'held' not in r:return -1e5
 return 1000*(r['reason']=='held')+r['held']-r['tilt']-.3*r['peak']-r['travel']-100*max(0,r['rate']-1)
def diversify(rows,n):
 ordered=sorted(range(len(rows)),key=lambda i:score(rows[i]['run']),reverse=True)
 out=[]
 for cols in [(0,1),(0,1,2,3),(0,1,2,3,4)]:
  seen=set()
  for i in ordered:
   key=tuple(rows[i]['pose']['grid'][j] for j in cols)
   if key in seen or i in out:continue
   seen.add(key);out.append(i)
   if len(out)==n:return out
 raise ValueError(n)
