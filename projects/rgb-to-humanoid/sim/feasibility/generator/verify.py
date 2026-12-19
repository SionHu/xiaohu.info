import json,sys,itertools,math
from pathlib import Path
p=Path(sys.argv[1]);d=json.loads((p/'map.json').read_text())
keys=list(itertools.product(d['hands'],d['masses_g'],d['friction'],d['offsets_mm']))
assert len(keys)==len(set(keys))==len(d['cases'])
for i,(key,c) in enumerate(zip(keys,d['cases'])):
 assert key==tuple(c[x] for x in ['hand','mass','mu','offset']) and i==c['id']
 frames=json.loads((p/f'{i}.json').read_text());assert len(frames)==88
 assert abs(frames[0][0][-1][1]*1000-c['offset'])<.01
 for poses,points,force in frames:
  assert all(len(x)==7 and all(map(math.isfinite,x)) for x in poses)
  assert force>=0 and math.isfinite(force)
 if c['status']=='stack':
  assert c['held']>=130 and c['deck']==0 and c['penetration']<=2 and c['error']<=8
  assert frames[-1][-1]==0 and frames[-1][0][-1][2]*1000>1.4*d['height_mm']
  assert max(x[2] for x in [fr[0][-1] for fr in frames])>.08
print('Checked',len(keys),'trials')
