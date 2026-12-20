"""Release gates for the stationary P123 benchmark. No native build needed for archived outputs."""
import csv,hashlib,io,sys
import optimize_p123 as lab
from stationary import fail,c,np,json

def check_pose(actual,expected):
 # Cross-platform trigonometric roundoff in regenerated seeds only.
 # Stored plans, commands, scores and pass/fail gates are checked separately.
 assert actual.keys()==expected.keys()
 for k in actual:
  if k in ('shift','twist','close'):
   np.testing.assert_allclose(actual[k],expected[k],rtol=0,atol=1e-12)
  else:assert actual[k]==expected[k]

def check_run(r,ctl):
 if 'blocked' in r:
  assert r=={'blocked':True}
  return
 if ctl and 'damping' in ctl:
  assert r['updates']==250 and 0<r['trimMs']<=5.000000001
 else:assert 'updates' not in r
 assert np.isfinite([r[k] for k in ('minJ','speed','pen','lift','shear','peakN','delayMm')]).all()
 assert 0<r['minJ']<=1 and 0<=r['held']<=160
 assert 0<=r['peakMs']<2100 and min(r['loads'])>=0
 if r['trigger'] is not None:
  assert ctl and 0<r['trigger']<800 and r['trigger']%5==0
  assert any(t is not None and t<r['trigger'] for t in r['first'])
 else:assert r['delayMm']==0
 if fail(r)=='held':
  assert r['last'] and r['held']>=145 and r['lift']>20 and r['speed']<=1 and r['pen']<2 and not r['deck']

def verify(folder,record=False):
 assert __debug__
 hashes={}
 def load(name):
  b=(folder/name).read_bytes()
  hashes[name]=hashlib.sha256(b).hexdigest()
  return json.loads(b)
 s=load('search.json');report=load('results.json')
 assert s['source']==report['source']==lab.source() and report['engine']==lab.mj.__version__
 for h in c.hands:
  seen=[]
  for g,n in enumerate([24,12,12]):
   plans=lab.proposals(h) if g==0 else lab.refine(h,lab.elites(seen,4),g-1)
   trial=s['screen'][h][len(seen):len(seen)+n]
   for p,a in zip(plans,trial,strict=True):
    check_pose(a['plan'],p)
    assert len(a['runs'])==1 and not a['control']
    check_run(a['runs'][0],None)
   seen.extend(trial)
  assert len(s['screen'][h])==48
  shortlist=[a for a in s['finalists'] if a['plan']['hand']==h]
  assert lab.portfolio(seen)==[a['plan'] for a in shortlist]
  assert lab.elites(shortlist,1)[0]==s['poses'][h]
  options=[a for a in s['feedback'] if a['plan']['hand']==h]
  assert [a['control'] for a in options]==lab.controls
  assert all(a['plan']==s['poses'][h] for a in options)
  for a in shortlist+options:
   assert len(a['runs'])==len(lab.tune)
   for r in a['runs']:check_run(r,a['control'])
  assert max(options,key=lambda a:lab.rank(a['runs']))['control']==s['controllers'][h]
 assert not set(lab.screen+lab.tune)&set(lab.grid+lab.extra)
 buf=io.StringIO()
 w=csv.writer(buf,lineterminator='\n')
 fields=['held','last','speed','peakMs','pen','minJ','trigger','delayMm','lift','shear','peakN','deck','updates','trimMs']
 w.writerow(['sku','hand','method','direction','twist_deg','mu','offset_mm','set','pair_pass','step_ms','outcome']+fields+['mean_R_N','mean_L_N'])
 for row,(h,name,p,ctl) in zip(report['rows'],lab.experiments(s),strict=True):
  assert (row['hand'],row['method'],row['control'])==(h,name,ctl)
  if name=='baseline':
   check_pose(row['plan'],p)
   assert row['plan']==s['screen'][h][0]['plan']
  else:assert row['plan']==p
  p=row['plan']
  for i,(a,(mu,y)) in enumerate(zip(row['cases'],lab.grid+lab.extra,strict=True)):
   assert (a['mu'],a['offset'])==(mu,y)
   assert len(a['runs'])==2 and a['passed']==all(fail(r)=='held' for r in a['runs'])
   for dt,r in zip([1,.5],a['runs']):
    check_run(r,ctl)
    w.writerow(['P123',h,name,p['direction'],p['twist'],mu,y,'grid' if i<9 else 'extra',a['passed'],dt,fail(r)]+[r.get(k) for k in fields]+r.get('loads',[None,None]))
   if i<9 and not a['runs'][0].get('blocked'):
    frames=load(f'{h}-{name}-{i}.json')
    assert [f[0] for f in frames]==list(range(0,2100,50))+[2095]
    for t,links,shape,contacts,loads,lift in frames:
     assert np.shape(shape)==(90,3) and np.isfinite(shape).all()
     assert np.isfinite(links).all() and len(links)%2==0 and min(loads)>=0
     assert abs(min(v[2] for v in shape)*1000-4-lift)<.01
  print(h,name,[sum(a['passed'] for a in cases) for cases in (row['cases'][:9],row['cases'][9:])])
 if record:
  (folder/'trials.csv').write_text(buf.getvalue())
  c.save(folder/'manifest.json',hashes)
 assert (folder/'trials.csv').read_text()==buf.getvalue()
 assert json.loads((folder/'manifest.json').read_text())==hashes
if __name__=='__main__':verify(lab.root,'--record' in sys.argv)
