"""Join frozen benchmark and changed strategy by full trial key, and export rig metadata."""
import csv
from p123 import *
from bag_tools import shoes
assert variant
def load(path):return json.loads(path.read_text())
def save(path,data):path.write_text(json.dumps(data,indent=1)+'\n')
def describe():
 meta={}
 for n in cfg['hands']:
  m,_=make(n)
  idx=[i for i in range(1,min(m.flex_vertbodyid)) if m.body(i).name.startswith('pad_')]
  meshes=[i for i in range(1,min(m.flex_vertbodyid)) if i not in idx]
  count=len(load(out.parent/'0.json')[0][0]) if n=='dex1' else max(x['index'] for x in load(out.parent.parent/'visual-links.json')[n])+1
  assert len(meshes)==count*(1 if chips else 2)
  meta[n]=dict(links=count,pads=[(2*m.geom_size[m.body_geomadr[i]]).tolist() for i in idx],padMass_g=round(float(sum(m.body_mass[i] for i in idx))*1000,2))
 save(out/'rig.json',meta)
def compare():
 a=load(out.parent/'results.json');b=load(out/'results.json')
 assert len(a)==len(b)==81
 rows=[]
 for old,new in zip(a,b,strict=True):
  key={k:old[k] for k in ('id','hand','height','mu','offset')}
  assert all(new[k]==v for k,v in key.items())
  for label,x in [('original',old),('revised',new)]:
   for k in ('decision','flag','lifted','status','lift','held','force','error','overlap','rate','repeat','repeatLift','repeatRate','repeatOverlap','minSignedVolumeRatio'):
    key[label+'_'+k]=x[k]
  key['supportSamples']=new['pad_hold' if chips else 'bilateral']
  rows.append(key)
  for frame in load(out/(str(new['id'])+'.json')):
   dims=load(out/'rig.json')[new['hand']]
   assert len(frame[0])==dims['links']*(1 if chips else 2)
   assert len(frame[4] if chips else [])==len(dims['pads'])
 with (out/'comparison.csv').open('w') as f:
  w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n');w.writeheader();w.writerows(rows)
 for handname in cfg['hands']:
  for group in (a,b):
   r=[c for c in group if c['hand']==handname]
   print(handname,'lifted/held/placed/review',sum(c['lifted'] for c in r),sum(c['held']>=145 and not c['flag'] for c in r),sum(c['decision']=='placed' for c in r),sum(bool(c['flag']) for c in r))
describe()
if (out/'results.json').exists():compare()
