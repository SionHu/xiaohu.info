"""Freeze common hand plans for both geometries and both flavors."""
from run import *
from itertools import product
seed=json.loads(Path('can-seed.json').read_text())
report={}
for n,v in seed['hands'].items():
 if n=='brainco':
  finalists=json.loads(Path('../brainco-profile.json').read_text())
  v.update(finalists[0]['plan'])
  report[n]=finalists
  continue
 models=[build(n,.03302,.03683,.09525,v['tilt'],profile=p) for p in (True,False)]
 rows=[]
 for dx,dz,fraction in product([0,-.003,.003] if n!='dex1' else [0],[0,-.003,.003],[1,.85]):
  center=np.array(v['center'])+models[0][1].inv().apply([dx,0,dz])
  op=np.array(v['open']);cl=op+fraction*(np.array(v['close'])-op)
  tests=[trial(n,m,(op,cl,center),.50,0)[0] for m in models]
  rows.append(dict(center=center.tolist(),close=cl.tolist(),tests=tests))
 def score(row):
  a=row['tests']
  return (sum(c['status']=='stack' for c in a),-sum(c['status']=='collision' for c in a),sum(c['held'] for c in a),-sum(c['error'] for c in a),-sum(c['penetration'] for c in a))
 best=max(rows,key=score)
 v.update(center=best['center'],close=best['close'])
 report[n]=rows
 print(n,[c['status'] for c in best['tests']],flush=True)
for file in ['can','beef-pate','beef-profile','ocean-pate']:
 path=Path(file+'.json')
 cfg=json.loads(path.read_text());cfg['hands']=seed['hands']
 path.write_text(json.dumps(cfg,indent=2)+'\n')
Path('../can-planner.json').write_text(json.dumps(report,indent=2)+'\n')
