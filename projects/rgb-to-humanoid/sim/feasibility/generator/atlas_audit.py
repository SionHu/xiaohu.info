"""Recompute all published counts and verify files. Run with --record to write."""
from atlas_census import *
from atlas_trials import conditions,pick
from atlas_validation import settings,winner
from collections import Counter
import csv,io,sys
def ok(r):
 if r['reason']=='overlap':return False
 assert np.isfinite([r[k] for k in ['peak','pen','tilt','rate','linkPeak','travel']]).all()
 passed=r['held']>=130 and r['last'] and r['rate']<=1 and r['pen']<2 and not r['deck']
 assert passed==(r['reason']=='held') and 0<=r['held']<=140
 return passed
def both(pair):
 assert len(pair)==2
 return all(list(map(ok,pair)))
def totals(rows):
 return sum(both(a['pair']) for a in rows)
def compact_ok(r):
 if r[0]=='overlap':return False
 assert (r[0]=='held')==(r[1]>=130 and r[2] and r[3]<=1 and r[4]<2 and not r[5])
 return r[0]=='held'
def check(h,w):
 grid=read(h,'grid')
 runs=read(h,'census')
 poses=read(h,'holds')
 assert len(grid)==60480==len(set(tuple(r[:5]) for r in grid))
 assert [a[0] for a in runs]==[i for i,r in enumerate(grid) if r[5]>=0]
 passes=set()
 fails=Counter()
 for idx,a,*b in runs:
  assert len(b)<=1 and (not compact_ok(a) or len(b)==1)
  if compact_ok(a) and compact_ok(b[0]):passes.add(idx)
  else:fails[a[0] if a[0]!='held' else 'split']+=1
 assert sorted(passes)==[x['index'] for x in poses]
 for p in poses:
  assert p['pose']['grid']==grid[p['index']][:5] and both(p['pair'])
 def counts(col,n):
  g=Counter(a[col] for a in grid if a[5]>=0)
  v=Counter(grid[i][col] for i in passes)
  return [[v[i],g[i]] for i in range(n)]
 summaries=counts(0,42)
 lib=read(h,'library')
 guided=read(h,'screen')
 assert len(guided)==480
 assert set(lib['poses'])|set(lib['rejected'])=={str(i) for i,r in enumerate(guided) if ok(r['run'])}
 assert all(both(a['pair']) for a in lib['poses'].values())
 assert all(not ok(v) for v in lib['rejected'].values())
 assert list(map(str,lib['selected']))==pick(lib['poses'])
 def progress(n):
  ids=[a['pose']['grid'] for k,a in lib['poses'].items() if int(k)<n]
  return [n,len(ids),len(set(i[0] for i in ids)),len(set(tuple(i[:2]) for i in ids))]
 stress=read(h,'trials')
 views=read(h,'views')
 assert set(views)==set(lib['poses'])|{'prior'}
 assert [a['key'] for a in stress]==['prior']+list(map(str,lib['selected']))
 for a in stress:
  key=a['key']
  assert len(views[key]['frames'])==39
  if key!='prior':assert a['pose']==lib['poses'][key]['pose']
  assert [r['condition'] for r in a['cases']]==conditions
  for row in a['cases']:
   held=both(row['pair'])
   for dt,r in zip([1,.5],row['pair']):
    w.writerow([h,key,*row['condition'],dt,int(held),r['reason']]+[r.get(k) for k in fields])
  a['counts']=[totals(a['cases'][x:y]) for x,y in [(0,27),(27,33),(33,37),(37,41)]]
 val=json.load(open(root/'validation.json'))[h]
 assert val['key']==max(stress,key=winner)['key']
 assert [x['condition'] for x in val['cases']]==settings()
 assert totals(val['cases'])==winner(val)
 rand=read(h,'random')
 assert len(rand)==200
 accepted={tuple(grid[i][:5]) for i in passes}
 assert all((tuple(a['pose']['grid']) in accepted)==both(a['pair']) for a in rand)
 assert all((tuple(a['pose']['grid']) in accepted)==(str(i) in lib['poses']) for i,a in enumerate(guided[:384]))
 report=dict(clear=len(runs),passes=len(passes),fail=fails,bands=counts(2,3),directions=summaries,random=totals(rand),
  progress=[progress(n) for n in [96,192,288,384,480]],tests=[a['counts'] for a in stress])
 print(h,report['clear'],report['passes'],len([x for x,n in summaries if x]),report['bands'],report['fail'],report['progress'],report['tests'])
 return report
fields=['held','last','rate','pen','deck','peak','linkPeak','tilt','travel','slip']
if __name__=='__main__':
 assert __debug__
 buf=io.StringIO()
 writer=csv.writer(buf,lineterminator='\n')
 writer.writerow(['hand','pose','mass_g','friction','offset_mm','force_y_N','step_ms','pair_pass','outcome',*fields])
 report={h:check(h,writer) for h in c.hands}
 report['vectors']=np.round(dirs,7).tolist()
 if '--record' in sys.argv:
  c.save(root/'report.json',report)
  (root/'conditions.csv').write_text(buf.getvalue())
 assert json.load(open(root/'report.json'))==report and (root/'conditions.csv').read_text()==buf.getvalue()
 files=[*root.glob('*.json'),root/'conditions.csv',*Path('.').glob('atlas*.py'),Path('p118.py'),Path('run.py'),Path('beef-profile.json'),Path('orientation.py'),c.dest/(sku+'-paths.json'),c.folder/'can-results.json',*(c.out/'web'/f'{sku}-{h}-0.json' for h in c.hands)]
 hashes={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in files if f.name!='manifest.json'}
 if '--record' in sys.argv:c.save(root/'manifest.json',hashes)
 assert json.load(open(root/'manifest.json'))==hashes
