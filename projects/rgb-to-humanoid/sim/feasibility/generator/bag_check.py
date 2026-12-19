from p123 import *
def volumes(p):
 a,b,c,d=np.moveaxis(p[:,np.array(cells)],2,0)
 return np.einsum('ijk,ijk->ij',np.cross(b-a,c-a),d-a)
def check():
 mins=[];neg=[];maxs=[]
 for f in out.glob('[0-9]*.json'):
  frames=json.loads(f.read_text());assert len(frames)==75
  vs=np.array([fr[1] for fr in frames])
  assert vs.shape==(75,90,3) and np.isfinite(vs).all()
  ratios=volumes(vs)/volumes(pts[None])
  mins.append(ratios.min());maxs.append(ratios.max())
  if ratios.min()<=0:neg.append(f.stem)
 print(out.name,len(mins),min(mins),max(maxs),len(neg),neg[:10])
if __name__=='__main__':check()

def score():
 import csv
 cases=json.loads((out/'results.json').read_text())
 assert len(cases)==81
 for c in cases:
  a=json.loads((out/(str(c['id'])+'.json')).read_text())
  v=np.array([f[1] for f in a])
  ratio=volumes(v)/volumes(pts[None])
  c['minSignedVolumeRatio']=round(float(ratio.min()),5)
  c['flag']='Mesh inversion' if ratio.min()<=0 else 'Joint speed above limit' if max(c['rate'],c['repeatRate'])>1 else 'Timestep disagreement' if c['status']!=c['repeat'] else ''
  c['decision']='review' if c['flag'] else c['status']
  c['lifted']=not c['flag'] and min(c['lift'],c['repeatLift'])>=20
 (out/'results.json').write_text(json.dumps(cases,indent=1)+'\n')
 with (out/'results.csv').open('w') as f:
  w=csv.DictWriter(f,fieldnames=cases[0],lineterminator='\n');w.writeheader();w.writerows(cases)
if __name__=='__main__':score()
