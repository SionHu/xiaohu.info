"""Use upstream HuRo Stage 8 with a fixed wrist, one short RGB landmark sequence per SKU."""
from hand_fit import *
from pipeline.retargeting.retargeter import solve_retargeting,pk,jaxlie,jnp,yourdfpy
import io
def urdf(n,m,anchors):
 root=E.Element('robot',name=n)
 for i in range(1,m.body('item').id):
  E.SubElement(root,'link',name=m.body(i).name)
  if i==1:continue
  joint=m.body_jntnum[i];j=m.body_jntadr[i]
  name=m.joint(j).name if joint else 'fixed'+str(i)
  link=E.SubElement(root,'joint',name=name,type=('prismatic' if m.jnt_type[j]==2 else 'revolute') if joint else 'fixed')
  E.SubElement(link,'parent',link=m.body(m.body_parentid[i]).name);E.SubElement(link,'child',link=m.body(i).name)
  E.SubElement(link,'origin',xyz=vec(m.body_pos[i]),rpy=vec(R.from_quat(np.roll(m.body_quat[i],-1)).as_euler('xyz')))
  if joint:
   E.SubElement(link,'axis',xyz=vec(m.jnt_axis[j]))
   lim=specs[n]['limits'][name]
   E.SubElement(link,'limit',**{k:str(lim[k]) for k in ('lower','upper','velocity','effort')})
   if 'mimic' in lim:E.SubElement(link,'mimic',**lim['mimic'])
 for k,i in enumerate(tips[n]):
  name='contact'+str(k)
  E.SubElement(root,'link',name=name)
  link=E.SubElement(root,'joint',name='anchor'+str(k),type='fixed')
  E.SubElement(link,'parent',link=m.body(i).name);E.SubElement(link,'child',link=name)
  E.SubElement(link,'origin',xyz=vec(anchors[k]))
 return yourdfpy.URDF.load(io.BytesIO(E.tostring(root)),load_meshes=False)
def basis(p):
 u=p[1:].mean(0);u/=np.linalg.norm(u)
 v=p[1]-p[2:].mean(0);v-=v@u*u;v/=np.linalg.norm(v)
 return np.array([u,v,np.cross(u,v)])
def solve(n,inputs):
 m,r,adr,anchors,fk=kinematics(n);robot=pk.Robot.from_urdf(urdf(n,m,anchors))
 inds=[list(robot.joints.actuated_names).index(m.joint(j).name) for j in adr]
 links=list(robot.links.names)
 local=[links.index('wrist')]+[links.index('contact'+str(i)) for i in range(len(anchors))]
 q=np.array(cfg[n]['close']);init=q[np.argsort(inds)]
 p=np.vstack([np.zeros(3),r.inv().apply(fk(q))+cfg[n]['center']])
 actual=np.asarray(robot.forward_kinematics(jnp.array(init)))[local,4:]
 assert np.max(abs(actual-p))<1e-5,(p,actual)
 K=len(local);H=len(inputs);t=len(inputs[0]);pts=[]
 for clip in inputs:
  ref=np.array(clip)[:,[0,4,8,12,16,20][:K]];ref-=ref[:,:1]
  # Align a common wrist frame per clip, preserving relative finger motion.
  B=basis(ref.mean(0))
  x=ref@B.T@basis(p)
  x*=np.linalg.norm(p[1:],axis=1).mean()/np.linalg.norm(x[:,1:],axis=2).mean()
  pts.extend([*x,x[-1]])
 P=jnp.array(pts);T=len(P);J=len(q)
 mask=jnp.tile(jnp.array([1.]*t+[0.]),H)
 w=dict(local_alignment=1.,global_alignment=65.,joint_smoothness=.2,hand_smoothness_scale=1.,ego_view_rot=0.,ego_view_pos=0.,joint_limit=100.)
 sol,cost=solve_retargeting(robot,P,jnp.array(local),jnp.ones((K,K)),jnp.ones((T,K))*mask[:,None],P[:,1:],jnp.array(local[1:]),jnp.ones((T,K-1))*mask[:,None],jnp.ones(J),jnp.array(init),w,jnp.full(J,.12),mask,0,jaxlie.SE3.identity((T,)),jnp.zeros(T),jnp.ones(J))
 sol=np.asarray(sol)[:,inds].reshape(H,t+1,J)[:,:t]
 assert np.isfinite(sol).all()
 print(n,float(cost),sol.shape,flush=True)
 return np.clip(sol,*m.jnt_range[adr].T)
if __name__=='__main__':
 data=json.load(open(sys.argv[1]))
 for n in tips:
  result=solve(n,[v['points'] for v in data.values()])
  for v,a in zip(data.values(),result):v[n]=a.tolist()
  json.dump(data,open(sys.argv[2],'w'),indent=1)
