"""Compare against an archived feasibility directory, e.g. revision 9fd2e65."""
import csv,json,sys
from pathlib import Path
root=Path(__file__).resolve().parent.parent
prev=Path(sys.argv[1])
def read(p):return json.loads(p.read_bytes())
checks,old=[read(p/'checks.json') for p in (root,prev)]
limits=read(root/'drives.json')['brainco']
report={}
rows=[]
for sku in ('beef-profile','beef-pate','ocean-pate','petites'):
 path=root/sku/'rgb'
 before=prev/sku/'rgb'
 tests=list(csv.DictReader((path/'stability.csv').open()))
 flags={}
 def ok(c,a):return int(c['status']=='stack' and not a['speed'] and not a['conflict'])
 for c,b in zip(read(path/'map.json')['cases'],read(before/'map.json')['cases'],strict=True):
  i=c['id']
  assert all(c[k]==b[k] for k in ('id','mass','offset','mu','hand','seed','xy_mm'))
  image=f"view-{c['seed']}.png"
  assert (path/image).read_bytes()==(before/image).read_bytes()
  if c['hand']!='brainco':
   assert all(c[k]==v for k,v in b.items())
   continue
  off=c['control']
  assert len(read(path/f'off-{i}.json'))==88
  assert all(v<=l['effort']+.00001 for v,l in zip(off['peakEffort'],limits,strict=True))
  repeat=tests[i]['off_status_0.5ms']
  flags[i]=dict(speed=any(v>l['velocity'] for v,l in zip(off['peakRate'],limits,strict=True)),repeat=repeat,conflict=(repeat=='stack')!=(off['status']=='stack'))
  a=checks[sku]['rgb'][i]
  rows.append(dict(sku=sku,id=i,mass_g=c['mass'],mu=c['mu'],offset_mm=c['offset'],prior_raw=b['status'],prior_off_raw=b['withoutFeedback'],prior=ok(b,old[sku]['rgb'][i]),off_raw=off['status'],on_raw=c['status'],off=ok(off,flags[i]),on=ok(c,a),off_repeat=repeat,on_repeat=a['repeat'],off_speed=flags[i]['speed'],on_speed=a['speed'],off_error_mm=off['error'],on_error_mm=c['error'],off_peak_N=off['peakLoad'],on_peak_N=c['peakLoad'],trigger_ms=c['trigger']))
 block=rows[-27:]
 counts={k:sum(r[k] for r in block) for k in ('prior','off','on')}
 print(sku,counts,sum(r['trigger_ms']!=None for r in block),sum(x['conflict'] for x in checks[sku]['rgb']))
 report[sku]=dict(flags=flags,**counts)
print('raw off/on, helped/hurt',*[sum(r[k]=='stack' for r in rows) for k in ('off_raw','on_raw')],sum(r['on']>r['off'] for r in rows),sum(r['on']<r['off'] for r in rows))
(root/'feedback.json').write_text(json.dumps(report)+'\n')
with (root/'feedback.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n');w.writeheader();w.writerows(rows)
