"""Record contact locations on the can in millimeters, as well as link poses."""
from atlas_trials import *
def record(job):
 h,key,p,expected,full=job
 frames=[]
 areas=np.zeros((3,12))
 fn=run.trial
 def wrap(*args,**kw):
  original=kw['audit']
  def audit(k,m,d,signals):
   original(k,m,d,signals)
   shot=(k==1500 or (full and (k%50==0 or k==1895)))
   if not shot and k<1200:return
   pts=[]
   for i,ct in enumerate(d.contact):
    if m.nbody-1 not in m.geom_bodyid[ct.geom] or 2 not in m.geom_contype[ct.geom]:continue
    f=np.zeros(6)
    mj.mj_contactForce(m,d,i,f)
    if f[0]<=.01:continue
    pts.append(ct.pos.round(5).tolist())
    if k>=1200:
     x,y,z=d.xmat[-1].reshape(3,3).T@(ct.pos-d.xpos[-1])*1000
     areas[int(z>=-16)+int(z>=16),int(np.floor(np.arctan2(y,x)*6/np.pi))%12]+=f[0]/140
   if shot:frames.append([np.c_[d.xpos[1:],d.xquat[1:]].round(6).tolist(),pts])
  kw['audit']=audit
  return fn(*args,**kw)
 with patch.object(run,'trial',wrap):
  result=evaluate((h,p,nominal,1))
 assert result['reason']==expected['reason'] and result['held']==expected['held']
 return key,dict(frames=frames,areas=areas.round(5).tolist())
if __name__=='__main__':
 with ProcessPoolExecutor(3) as pool:
  for h in c.hands:
   lib=json.load(open(root/(h+'-library.json')))
   jobs=[(h,k,row['pose'],row['pair'][0],int(k) in lib['selected']) for k,row in lib['poses'].items()]
   jobs.append((h,'prior',prior(h),dict(reason='held',held=evaluate((h,prior(h),nominal,1))['held']),True))
   frames=dict(pool.map(record,jobs,chunksize=2))
   c.save(root/(h+'-views.json'),frames)
   print(h,len(frames),flush=True)
