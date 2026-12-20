"""Record and cross-check each 1 ms run from can_search.py."""
from can_search import *
def replay(row):
 frames=[]
 original=run.trial
 def wrapped(*args,**kwargs):
  audit=kwargs['audit']
  def record(k,m,d,signals):
   audit(k,m,d,signals)
   if k%50 and k!=1895:return
   contacts=[]
   for i,ct in enumerate(d.contact):
    if m.nbody-1 in m.geom_bodyid[ct.geom] and 2 in m.geom_contype[ct.geom]:
     f=np.zeros(6)
     mj.mj_contactForce(m,d,i,f)
     if f[0]>.01:contacts.append(ct.pos.round(5).tolist())
   frames.append([np.c_[d.xpos[1:],d.xquat[1:]].round(6).tolist(),contacts])
  kwargs['audit']=record
  return original(*args,**kwargs)
 h,t,g,mu,y,sub,r=row
 with patch.object(run,'trial',wrapped):
  fresh=trial(row[:-1])
 assert fresh['reason']==r['reason'] and fresh['held']==r['held'] and len(frames)==39
 np.testing.assert_allclose(fresh['trace'],r['trace'],atol=.01)
 return frames
if __name__=='__main__':
 data=json.load(open(c.folder/'can-results.json'))
 with ProcessPoolExecutor(6) as pool:
  for h in hands:
   rows=[x for x in data['tests'] if x[0]==h and x[5]==1]
   c.save(c.folder/('can-'+h+'.json'),list(pool.map(replay,rows)))
