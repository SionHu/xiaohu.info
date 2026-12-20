"""Recompute scoring, compare admission and commands, and gate publication on positive J."""
from flex_select import choose
from flex_sweep import c,scale,dest,fingerprint
import json,sys,csv,io,hashlib,itertools
from pathlib import Path
import numpy as np
record='--record' in sys.argv
files=[Path(p) for p in ['flex_bench.py','flex_refit.py','flex_select.py','refit.py']]+[dest/'bench.json']
bench=json.load(open(dest/'bench.json'))
buf=io.StringIO()
writer=csv.writer(buf,lineterminator='\n')
writer.writerow(['sku','grid','hand','direction','twist_deg','candidate','friction','offset_mm','material','decision','reason']+[k+'_'+dt for dt in ['1ms','0.5ms'] for k in ['status','min_J','step_min_J','held','lift_mm','error_mm','peak_speed_ratio','overlap_mm','bilateral','final_height_mm','settle_speed']])
def audit(a,s):
 if not a['runs']:
  assert a['decision']=='obstructed'
  return
 x,y=a['runs']
 for r in (x,y):
  assert 0<r['volume']<=r['stepMinimum']<=1
  assert all(np.isfinite(v) for v in r.values() if not isinstance(v,str))
  if r['status']=='placed':
   assert r['held']>=145 and r['overlap']<=2 and r['error']<=25 and r['finalHeight']>=240 and r['settleSpeed']<=.1
 reason=('Joint speed' if max(x['rate'],y['rate'])>1 else 'Timestep disagreement' if x['status']!=y['status'] else 'Bilateral contact' if s=='p123' and x['status']=='placed' and min(x['bilateral'],y['bilateral'])<145 else '')
 assert a['reason']==reason and a['decision']==('review' if reason else x['status'])
def compare(s,stage,old,new):
 for r,t in zip(old,new,strict=True):
  assert all(r[k]==t[k] for k in r if k!='cases')
  for a,b in zip(r['cases'],t['cases'],strict=True):
   assert (a['mu'],a['offset'])==(b['mu'],b['offset'])
   if not a['runs']:assert a==b
   assert len(a['runs'])==len(b['runs'])
   audit(b,s)
   if 'frame' in a:
    assert np.isfinite(b['frame'][1]).all() and np.shape(b['frame'][1])==np.shape(a['frame'][1])
   for name,v in ([('strain',b)] if stage=='reselected' else [('original',a),('strain',b)]):
    writer.writerow([s,stage,r['hand'],r['direction'],r['twist'],r.get('index',''),v['mu'],v['offset'],name,v['decision'],v['reason']]+([run.get(k,'') for run in v['runs'] for k in ('status','volume','stepMinimum','held','lift','error','rate','overlap','bilateral','finalHeight','settleSpeed')] or ['']*22))
def write(p,obj):
 if record:c.save(p,obj)
 assert json.load(open(p))==obj
def read(p):
 files.append(p)
 return json.load(open(p))
for s in ['p123','p062']:
 base=read(c.folder/(s+'.json'))
 now=read(dest/(s+'.json'))
 prior=read(c.folder/'refit'/(s+'.json'))
 fit=read(dest/(s+'-refit.json'))
 assert base['mesh']==now['mesh'] and base['site']==now['site']
 assert now['engine']==fit['engine']==c.mj.__version__
 assert now['source']==fit['source']==fingerprint(s) and now['scale']==fit['scale']==scale
 compare(s,'canonical',base['rows'],now['rows'])
 for stage in ['rows','search']:compare(s,'finalist' if stage=='rows' else 'probe',prior[stage],fit[stage])
 summary=json.load(open(c.folder/'refit'/(s+'-summary.json')))
 for a,b in zip(summary['rows'],fit['rows'],strict=True):
  assert a['index']==b['index']
  a['cases']=b['cases']
 selected=read(dest/(s+'-selected.json'))
 assert selected['source']==fingerprint(s) and selected['scale']==scale
 summary['selected']=[]
 for h,b in zip(c.hands,selected['rows'],strict=True):
  winner=choose(fit['search'],h)
  assert all(v==b[k] for k,v in winner.items() if k!='cases')
  plan=c.pose(s,h,b['direction'],b['twist'])[0]
  delta=((np.array(b['shift'])-plan['shift'])*1000).tolist()
  assert [(a['mu'],a['offset']) for a in b['cases']]==list(itertools.product(c.mus,c.offsets))
  summary['selected'].append(dict(b,delta=delta))
 compare(s,'reselected',selected['rows'],selected['rows'])
 write(dest/(s+'-summary.json'),summary)
 tests=[b for b in bench if b['sku']==s]
 assert [t['dt_ms'] for t in tests]==[1,.5]
 for t in tests:
  assert t['load_N']>0 and t['compression_mm']>1 and t['recovery_error_mm']<1 and t['minJ']>0
 for k in ['load_N','compression_mm']:assert abs(tests[0][k]/tests[1][k]-1)<.05
 def count(data,h):
  a=[v for r in data['rows'] if r['hand']==h for v in r['cases'] if v['runs']]
  return dict(tested=len(a),passed=sum(v['decision']=='placed' for v in a),inverted=sum(v['reason']=='Flex inversion' for v in a),review=sum(v['decision']=='review' for v in a),minJ=min(r['volume'] for v in a for r in v['runs']))
 results={h:[count(data,h) for data in (base,now)] for h in c.hands}
 print(s,results)
 write(dest/(s+'-checks.json'),dict(press=tests,hands=results))
f=dest/'comparison.csv'
if record:f.write_text(buf.getvalue())
assert f.read_text()==buf.getvalue()
write(dest/'manifest.json',{str(p.relative_to(c.folder.parent)) if p.is_absolute() else str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in files})

# Compile and exercise the exact kernel in a temporary directory on every release.
# Never publish a host-specific shared object.
if not record:
 import tempfile,subprocess,shutil,os
 with tempfile.TemporaryDirectory() as tmp:
  for name in ('strain.py','flex_bench.py'):shutil.copy(name,tmp)
  subprocess.run(['cc','-O3','-shared','-fPIC','strain.c','-o',str(Path(tmp)/'libstrain.so'),'-lm'],check=True)
  subprocess.run([sys.executable,str(Path(tmp)/'flex_bench.py'),'--verify'],env=dict(os.environ,PYTHONPATH=str(Path.cwd())),check=True)
