"""Regenerate fixed and adaptive runs. Publish only if fixed replay matches."""
from run import build,trial,mj,sim
import sys,json,itertools,csv
from pathlib import Path
cfg=json.loads(Path(sys.argv[1]).read_text())
root=sim/'feasibility'/cfg['id']
base=json.loads((root/'map.json').read_text())
assert base['engine']==mj.__version__
assert all(base[k]==cfg[k] for k in cfg)
out=root/'adaptive'
out.mkdir(exist_ok=True)
cases=[]
for hand,v in cfg['hands'].items():
 for mass in cfg['masses_g']:
  model=build(hand,cfg.get('width_mm',cfg.get('diameter_mm'))/2000,cfg['height_mm']/1000,mass/1000,v['tilt'],profile='tray' if cfg.get('geometry')=='tray' else cfg.get('geometry')=='profile')
  for mu,off in itertools.product(cfg['friction'],cfg['offsets_mm']):
   idx=len(cases);file=f'{idx}.json'
   args=(hand,model,(v['open'],v['close'],v['center']),mu,off/1000,True)
   fixed,frames=trial(*args)
   fields=dict(id=idx,hand=hand,mass=mass,mu=mu,offset=off)
   assert base['cases'][idx]==dict(**fields,**fixed) and frames==json.loads((root/file).read_text()),idx
   result,frames=trial(*args,adaptive=True)
   if not off:assert result==fixed
   cases.append(dict(**fields,**result))
   (out/file).write_text(json.dumps(frames,separators=(',',':'),allow_nan=False))
 print(hand,sum(c['status']=='stack' for c in cases if c['hand']==hand),flush=True)
assert len(cases)==len(base['cases'])
(out/'map.json').write_text(json.dumps(dict(base,cases=cases,strategy='One simulator XY observation before approach. Recenter through lift, then transfer to the observed support. No grasp feedback or object guidance.'),separators=(',',':')))
with open(root/'paired.csv','w') as f:
 writer=csv.writer(f,lineterminator="\n")
 metrics=['status','lift','error','penetration','held','deck']
 writer.writerow(['case','hand','mass_g','friction','offset_mm']+[s+'_'+k for s in ['fixed','adaptive'] for k in ['status','lift_mm','error_mm','overlap_mm','held_samples','deck_contacts']])
 for a,b in zip(base['cases'],cases):
  writer.writerow([a[k] for k in fields]+[c[k] for c in [a,b] for k in metrics])
