"""Verify selection, decision gates and matching with the frozen directional grid."""
from refit import *
import csv,io,hashlib
record='--record' in sys.argv
buf=io.StringIO()
writer=csv.writer(buf,lineterminator='\n')
writer.writerow(['sku','hand','direction','twist','mu','offset_mm','fit','decision','reason','status_1ms','status_0.5ms','speed_ratio_1ms','speed_ratio_0.5ms','lift_mm_1ms','lift_mm_0.5ms','error_mm_1ms','error_mm_0.5ms'])
def audit(a):
 if a['decision']=='obstructed':
  assert not a['runs'] and a['reason'] in ('object','self','deck')
  return
 x,y=a['runs']
 flag=('Flex inversion' if min(r.get('volume',1) for r in (x,y))<=0 else
       'Joint speed' if max(x['rate'],y['rate'])>1 else
       'Timestep disagreement' if x['status']!=y['status'] else
       'Bilateral contact' if s=='p123' and x['status']=='placed' and min(x['bilateral'],y['bilateral'])<145 else '')
 assert a['reason']==flag and a['decision']==('review' if flag else x['status'])
 for r in (x,y):
  assert np.isfinite([r[k] for k in ('error','lift','rate','held','force','overlap')]).all()
  if r['status']=='placed':
   assert r['held']>=145 and r['error']<=25 and r['overlap']<=2
   if s in ('p123','p062'):assert r['finalHeight']>=240 and r['settleSpeed']<=.1
   else:assert r['upright']>.97 and not r['blocked'] and r['released'] and abs(r['gap'])<.005 and r['speed']<.1
files=[Path(k) for k in ('unload.py','refit.py','robust_refit.py','canonical.py')]
for s in poses:
 path=root/(s+'.json')
 data=json.load(open(path));files.extend([path,c.folder/(s+'.json')])
 assert data['sku']==s and data['engine']==c.mj.__version__
 grid=json.load(open(c.folder/(s+'.json')))['rows']
 rigid=s in ('p046','p010')
 assert len(data['search'])==(600 if rigid else 120)
 assert len(data.get('validation',[]))==(96 if rigid else 0)
 for r in data['search']+data.get('validation',[]):
  a,=r['cases'];audit(a)
 for h,r in zip(c.hands,data['rows'],strict=True):
  pool=[p for p in data['search'] if p['hand']==h]
  assert [p['index'] for p in pool]==list(range(200 if rigid else 40))
  assert all((a['mu'],a['offset'])==((.645,-2) if rigid else (.60,3)) for p in pool for a in p['cases'])
  if rigid:
   def rank(p):
    check=[q for q in data['validation'] if q['hand']==h and q['index']==p['index']]
    assert [(q['cases'][0]['mu'],q['cases'][0]['offset']) for q in check]==list(itertools.product([.34,.64],[-7,7]))
    assert all(q['shift']==p['shift'] and q['close']==p['close'] for q in check)
    group=[p]+check
    return sum(q['cases'][0]['decision']=='placed' for q in group),sum(score(q) for q in group)
   best=max(sorted(pool,key=score,reverse=True)[:8],key=rank)
  else:best=max(pool,key=score)
  assert all(best[k]==r[k] for k in best if k!='cases')
  orig=next(p for p in grid if all(p[k]==r[k] for k in ('hand','direction','twist')))
  shift=c.pose(s,h,r['direction'],r['twist'])[0]['shift']
  r['delta']=((np.array(r['shift'])-shift)*1000).tolist()
  for a,b in zip(orig['cases'],r['cases'],strict=True):
   assert a['mu']==b['mu'] and a['offset']==b['offset']
   audit(b)
   for fit,case in [('original',a),('refit',b)]:
    writer.writerow([s,h,r['direction'],r['twist'],a['mu'],a['offset'],fit,case['decision'],case['reason']]+([v[k] for k in ('status','rate','lift','error') for v in case['runs']] or ['']*8))
  print(s,h,r['direction'],r['twist'],[sum(a['decision']=='placed' for a in p['cases']) for p in (orig,r)])
 if rigid:
  study=root/(s+'-release.json')
  files.append(study)
  for r,(h,mm) in zip(json.load(open(study)),itertools.product(c.hands,[0,1,3]),strict=True):
   assert (r['hand'],r['release_mm'],r['direction'],r['twist'],r['index'])==(h,mm,'Top',0,0)
   orig=next(x for x in grid if x['hand']==h and x['direction']=='Top' and x['twist']==0)
   if mm==0:assert orig['cases']==r['cases']
   for a,b in zip(orig['cases'],r['cases'],strict=True):
    assert (a['mu'],a['offset'])==(b['mu'],b['offset'])
    audit(b)
    writer.writerow([s,h,'Top',0,b['mu'],b['offset'],'release_'+str(mm)+'mm',b['decision'],b['reason']]+[v[k] for k in ('status','rate','lift','error') for v in b['runs']])
 summary=dict(sku=s,rows=data['rows'],validation=rigid)
 file=root/(s+'-summary.json')
 if record:c.save(file,summary)
 assert json.load(open(file))==summary
file=root/'comparison.csv'
if record:file.write_text(buf.getvalue())
assert file.read_text()==buf.getvalue()
hashes={p.name+str(i):hashlib.sha256(p.read_bytes()).hexdigest() for i,p in enumerate(files)}
if record:c.save(root/'manifest.json',hashes)
assert json.load(open(root/'manifest.json'))==hashes
