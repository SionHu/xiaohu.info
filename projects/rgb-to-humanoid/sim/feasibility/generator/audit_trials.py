"""Audit the published rollouts and provide a per-trial comparison to the archived map."""
from run import *
import csv
from collections import Counter
root=sim/'feasibility'
def read(p):return json.loads(p.read_text())
drives=read(root/'drives.json')
links=read(root/'visual-links.json')
rows=[];flags={}
for sku in read(root/'catalog.json'):
 for mode,path in [('fixed',''),('exact','adaptive'),('rgb','rgb')]:
  if sku=='cat-can' and path:continue
  folder=root/sku/path
  cfg=read(folder/'map.json')
  flags.setdefault(sku,{})[mode]=[]
  if mode=='rgb':
   with (folder/'stability.csv').open() as f:repeat=list(csv.DictReader(f))
   assert len(repeat)==81
  legacy=read(Path(sys.argv[1])/sku/path/'map.json') if len(sys.argv)>1 else None
  assert len(cfg['cases'])==81
  for n in cfg['hands']:
   hulls=read(root/sku/(n+'.json'))
   assert Counter(h[0] for h in hulls)==Counter(l['index'] for l in links[n] for _ in range(l['pieces']))
  for i,c in enumerate(cfg['cases']):
   key={k:c[k] for k in ['id','hand','mass','mu','offset']}
   if legacy:
    old=legacy['cases'][i]
    assert all(old[k]==v for k,v in key.items())
   n=c['hand']
   frames=read(folder/f'{i}.json')
   assert len(frames)==88
   for poses,pts,nf in frames:
    assert len(poses)==max(l['index'] for l in links[n])+3
    assert np.allclose(np.linalg.norm(np.array(poses)[:,3:],axis=1),1,atol=2e-6)
   speed=max(v/l['velocity'] for v,l in zip(c['peakRate'],drives[n],strict=True))
   effort=max(v/l['effort'] for v,l in zip(c['peakEffort'],drives[n],strict=True))
   assert effort<=1.000001
   other=''
   if mode=='rgb':
    sample=repeat[i];assert int(sample['id'])==i and sample['status_1ms']==c['status'] and float(sample['error_1ms_mm'])==c['error']
    other=sample['status_0.5ms']
   conflict=bool(other and ((other=='stack')!=(c['status']=='stack')))
   flags[sku][mode].append(dict(speed=speed>1,conflict=conflict,repeat=other))
   rows.append(dict(repeat_status=other,timestep_flag=int(conflict),sku=sku,strategy=mode,**key,**({'previous':old['status']} if legacy else {}),status=c['status'],max_drive_effort_ratio=round(effort,5),max_driven_joint_speed_ratio=round(speed,5),speed_flag=int(speed>1),held_samples=c['held'],placement_error_mm=c['error'],overlap_mm=c['penetration']))
  block=rows[-81:]
  print(sku,mode,[sum(r['status']=='stack' for r in block[i:i+27]) for i in range(0,81,27)],'speed flags',sum(r['speed_flag'] for r in block),'flagged successes',sum(r['speed_flag'] and r['status']=='stack' for r in block))
assert len(rows)==1053
with (root/('hand-audit.csv' if len(sys.argv)>1 else 'current-audit.csv')).open('w') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
(root/'checks.json').write_text(json.dumps(flags,separators=(',',':')))
