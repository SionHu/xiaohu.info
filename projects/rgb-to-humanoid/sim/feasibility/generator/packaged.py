"""Free-body retail package transfer grid. Run from generator/."""
from run import *
from bag_tools import init_mimic
from functools import lru_cache
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import csv
cfg=json.load(open('beef-profile.json'))['hands']
rootdir=sim/'feasibility'
# Box is 16 oz contents plus 30 g estimated carton. Rice uses the listing's gross mass.
packages={'p046':dict(height=.183,width=.132,depth=.079,mass=.48359),
          'p010':dict(height=.298,width=.096,depth=.096,mass=.14061)}
def candidate(sku):
 rice=sku=='p010';p=packages[sku]
 for level,(name,h) in enumerate(zip(['Tie' if rice else 'Lip','Shoulder' if rice else 'Upper','Middle','Lower'],[.233,.192,.143,.096] if rice else [.168,.148,.111,.082])):
  for direction in (-1,0,1):
   if level>=2 and direction==0:continue
   x=direction*(.006 if rice and level==0 else p['width']*(.25 if rice else .35))
   if rice and level==0 and direction:
    yield dict(name='Wrapper '+('left' if direction<0 else 'right'),x=26*direction,z=278,side=0,pair=[[.026*direction,.015*sign,.278] for sign in [-1,1]])
    continue
   half=(np.sqrt((.010 if level==0 else .048)**2-x*x) if rice else .0395)
   side=direction if level>=2 else 0
   yield dict(name=name+' '+['left','center','right'][direction+1],x=round(x*1000,2),z=round(h*1000,2),side=side,pair=[[x,float(s*half),h] for s in [-1,1]])
@lru_cache(None)
def make(sku,n,side):
 v=cfg[n];root,w,b=hand(n)
 rot=R.from_euler('y',90,degrees=True) if n=='dex1' else R.from_euler('z',90,degrees=True)*R.from_euler('y',v['tilt'],degrees=True)*R.from_euler('x',-90,degrees=True)
 rot=R.from_euler('y',90*side,degrees=True)*rot
 b.set('quat',vec(np.roll(rot.as_quat(),1)))
 for j,row in zip(b.findall('joint'),rot.as_matrix()):j.set('axis',vec(row))
 E.SubElement(w,'geom',name='deck',type='box',size='.5 .28 .015',pos='.10 0 -.015',contype='4',conaffinity='7',friction='.5 .0005 .0001',solref='.004 1')
 item=E.SubElement(w,'body',name='item',pos='0 0 0')
 E.SubElement(item,'freejoint',name='floating')
 args=dict(contype='1',conaffinity='6',condim='4',friction='.35 .0005 .0001',solref='.004 1')
 if sku=='p046':
  E.SubElement(item,'geom',type='box',size='.066 .0395 .0915',pos='0 0 .0915',mass='.48359',**args)
 else:
  E.SubElement(item,'geom',type='cylinder',size='.048 .103',pos='0 0 .103',mass='.13461',**args)
  E.SubElement(item,'geom',type='cylinder',size='.031 .007',pos='0 0 .213',mass='.003',**args)
  tie=E.SubElement(item,'body',name='tie',pos='0 0 .220')
  for axis in ['1 0 0','0 1 0']:
   E.SubElement(tie,'joint',type='hinge',axis=axis,range='-.7 .7',stiffness='.06',damping='.0007',armature='.00001')
  E.SubElement(tie,'geom',type='cylinder',size='.010 .014',pos='0 0 .014',mass='.0015',**args)
  E.SubElement(tie,'geom',type='box',size='.023 .009 .012',pos='0 0 .040',mass='.00075',**args)
  E.SubElement(tie,'geom',type='box',size='.042 .015 .013',pos='0 0 .065',mass='.00075',**args)
 m=mj.MjModel.from_xml_string(E.tostring(root,encoding='unicode'))
 assert np.isclose(m.body_subtreemass[m.body('item').id],packages[sku]['mass'])
 assert np.all(m.actuator_forcelimited) and m.nmocap==0 and all(t==mj.mjtEq.mjEQ_JOINT for t in m.eq_type)
 return m,rot

def simulate(sku,n,site,mu,off,sub):
 rice=sku=='p010';side=site['side']
 m,rot=make(sku,n,side);v=cfg[n];d=mj.MjData(m)
 m.opt.timestep=.001/sub;m.geom_friction[m.geom_contype==2,0]=mu
 item=m.body('item').id
 ids=np.arange(1,item);obj=np.arange(item,m.nbody)
 op=np.array(v['open']);cl=np.array(v['close'])
 narrow=rice and site['z']==233
 # Pre-open finger joints for the full package, close deeper at the tie.
 if n=='dex3':op=np.array([0,.04,.04,.35,.42,.35,.42])
 if n=='brainco':op=np.array([1.50,.01,.14,.14,.14,.14])
 op=np.array(v.get('preshape',op))
 cl=op+(cl-op)*({'dex1':1.35,'dex3':1.38,'brainco':1.30}[n] if narrow else .88)
 start=np.array([site['x'],0,site['z']])*.001-rot.apply(v['center'])
 retreat=np.array([side*.145,0,0] if side else [0,0,.155])
 times=[0,1.45,1.85,2.3,3.1,3.55,3.95,4.85,5.2]
 keys=np.array([np.r_[start+delta,q] for delta,q in [(retreat,op),([0,0,0],op),([0,0,0],cl),([0,0,.105],cl),([.24,0,.105],cl),([.24,0,.002],cl),([.24,0,.002],op),(retreat+[.24,0,0],op),(retreat+[.24,0,0],op)]])
 if 'entry' in v:
  keys[0,:3]+=v['entry']
 adr=m.actuator_trnid[:,0];d.qpos[m.jnt_qposadr[adr]]=keys[0]
 init_mimic(n,d,[''])
 d.joint('floating').qpos[1]=off*.001
 mj.mj_forward(m,d)
 assert not np.any(d.contact.dist<-.0001),(sku,n,site,d.contact.dist)
 fingers=adr[3:];lim=m.jnt_range[fingers];prev=op.copy()
 speed=np.array([specs[n]['limits'][m.joint(i).name]['velocity'] for i in fingers])
 peak=pen=rate=load=0.;hold=0;frames=[];f=np.zeros(6)
 geom=np.flatnonzero(m.geom_contype==1);size=m.geom_size[geom]
 cyl=m.geom_type[geom]==int(mj.mjtGeom.mjGEOM_CYLINDER)
 blocked=False;stoppos=None;force=0
 for k in range(5201):
  if k%5==0:
   t=k*.001;i=min(7,np.searchsorted(times,t,side='right')-1);a=(t-times[i])/(times[i+1]-times[i])
   d.ctrl[:]=keys[i]+a*a*(3-2*a)*(keys[i+1]-keys[i])
   def ease(x):
    x=min(1,max(0,x));return x*x*(3-2*x)
   d.ctrl[0]+= .12*(ease((t-2.16)/.73)+ease((t-2.50)/.73))-.24*ease((t-2.30)/.80)
   # Stop an obstructed approach instead of driving the wrist through the package.
   if not blocked and k<=1450 and force>0 and (np.linalg.norm(d.ctrl[:3]-d.qpos[:3])>.003 or load>40):
    blocked=True;stoppos=d.qpos[:3].copy()
   if blocked:
    d.ctrl[:3]=stoppos+(keys[0,:3]-stoppos)*ease((t-1.45)/1.45)
    d.ctrl[3:]=op
   # Bound servo windup when a joint or wrist is physically obstructed.
   error=d.ctrl[:3]-d.qpos[:3]
   d.ctrl[:3]=d.qpos[:3]+error/max(1,np.linalg.norm(error)/.003)
   gap=.004 if n=='dex1' else .25
   q=d.qpos[m.jnt_qposadr[fingers]]
   d.ctrl[3:]=np.clip(d.ctrl[3:],q-gap,q+gap)
   prev=prev+np.clip(np.clip(d.ctrl[3:],*lim.T)-prev,-.005*speed,.005*speed)
   d.ctrl[3:]=prev
  mj.mj_step(m,d,nstep=sub)
  rate=max(rate,np.max(abs(d.qvel[m.jnt_dofadr[fingers]])/speed))
  if k%5:continue
  up=d.geom_xmat[geom,6:9]
  extent=np.sum(abs(up)*size,axis=1)
  if rice:extent[cyl]=np.linalg.norm(up[cyl,:2],axis=1)*size[cyl,0]+abs(up[cyl,2])*size[cyl,1]
  z=min(d.geom_xpos[geom,2]-extent)
  force=0.;links=set();contacts=[]
  for j,c in enumerate(d.contact):
   g,h=c.geom
   if m.geom_contype[g]==1:g,h=h,g
   if m.geom_contype[g]!=2 or m.geom_contype[h]!=1:continue
   pen=max(pen,-c.dist)
   mj.mj_contactForce(m,d,j,f)
   if f[0]>.01:
    force+=f[0];links.add(m.geom_bodyid[g]);contacts.append(c.pos.copy())
  load=max(load,force)
  if k>=1850:peak=max(peak,z)
  if 2300<=k<3100 and len(links)>=2 and z>.02:hold+=1
  if sub==1 and k%50==0:
   pose=lambda a:np.c_[d.xpos[a],d.xquat[a]].round(6).tolist()
   frames.append([pose(ids),pose(obj),np.round(contacts,5).tolist(),round(float(force),2)])
 assert abs(d.time-5.201)<1e-6 and np.isfinite(d.qpos).all()
 assert not np.any(d.qfrc_actuator[m.body_dofadr[item]:]) and not np.any(d.xfrc_applied) and not np.any(d.qfrc_applied)
 err=np.linalg.norm(d.subtree_com[item,:2]-[.24,0])
 upright=d.xmat[item,8];velocity=np.max(abs(d.qvel[m.body_dofadr[item]:]))
 status='overlap' if pen>=.002 else 'blocked' if blocked else 'placed' if hold>=145 and err<.025 and upright>.97 and abs(z)<.005 and velocity<.1 and not links else 'miss' if peak<.02 else 'slip' if hold<145 else 'unsettled'
 return dict(status=status,lift=round(float(peak*1000),2),error=round(float(err*1000),2),overlap=float(1000*pen),rate=float(rate),held=hold,force=round(float(load),2),upright=float(upright),speed=float(velocity),gap=float(z),released=not links,blocked=blocked),frames

def task(job):
 sku,i,n,r,mu,off=job
 t=list(candidate(sku))[r]
 a,frames=simulate(sku,n,t,mu,off,1)
 b,_=simulate(sku,n,t,mu,off,2)
 flag='Joint speed above limit' if max(a['rate'],b['rate'])>1 else 'Timestep disagreement' if a['status']!=b['status'] else ''
 decision='review' if flag else a['status']
 case=dict(id=i,hand=n,site=r,region=t['name'],x=t['x'],height=t['z'],side=t['side'],mu=mu,offset=off,**a,repeat=b['status'],repeatLift=b['lift'],repeatRate=b['rate'],repeatOverlap=b['overlap'],second=b,flag=flag,decision=decision,lifted=decision not in ('review','overlap','miss','blocked') and min(a['lift'],b['lift'])>=20)
 path=rootdir/sku/'trials'
 (path/f'{i}.json').write_text(json.dumps(frames,separators=(',',':'),allow_nan=False))
 print(sku,i,n,decision,flush=True)
 return case
if __name__=='__main__':
 from mesh_gate import approved
 for sku in sys.argv[1:] or packages:
  approved(sku)
  dest=rootdir/sku/'trials';dest.mkdir(exist_ok=True)
  sites=list(candidate(sku))
  jobs=[(sku,i,*args) for i,args in enumerate(product(cfg,range(10),[.15,.35,.65],[-10,0,10]))]
  with ProcessPoolExecutor(6) as pool:cases=list(pool.map(task,jobs))
  (dest/'map.json').write_text(json.dumps(dict(sku=sku,engine=mj.__version__,spec=packages[sku],sites=sites,cases=cases),allow_nan=False,separators=(',',':')))
  with (dest/'results.csv').open('w') as f:
   w=csv.DictWriter(f,fieldnames=[k for k in cases[0] if k!='second'],extrasaction='ignore',lineterminator='\n')
   w.writeheader();w.writerows(cases)
