"""Extract boundary faces and barycentric grasp coordinates from both collision meshes."""
from itertools import combinations,permutations
from pathlib import Path
import numpy as np,json
from pillow import mesh
root=Path('../p062')
def original():
 cells=[]
 for start in np.ndindex(4,2,5):
  for order in permutations(range(3)):
   p=np.array(start)
   seq=[np.ravel_multi_index(p,(5,3,6))]
   for axis in order:
    p[axis]+=1
    seq.append(np.ravel_multi_index(p,(5,3,6)))
   cells.append(seq)
 return np.array(json.loads((root/'discovery/map.json').read_text())['points']),cells
def describe(points,cells,sites):
 from collections import Counter
 faces=Counter(tuple(sorted(f)) for t in cells for f in combinations(t,3))
 assert max(faces.values())==2
 boundary=[list(f) for f,c in faces.items() if c==1]
 layers=len(points)//15
 assert len(boundary)==4*(8+6*(layers-1))
 coords=[]
 for site in sites:
  pair=[]
  for side in [0,2]:
   for face in boundary:
    if not all(i//layers%3==side for i in face):continue
    A=np.vstack([points[face,0],points[face,2],np.ones(3)])
    w=np.linalg.solve(A,[site['x']/1000,site['z']/1000,1])
    if min(w)>=-1e-8:
     pair.append(dict(face=face,w=w.tolist(),p=(w@points[face]).tolist()))
     break
  assert len(pair)==2
  coords.append(pair)
 return dict(points=points.tolist(),boundary=boundary,targets=coords,layers=layers)
def export():
 sites=json.loads((root/'discovery/map.json').read_text())['sites']
 return {k:describe(*args,sites) for k,args in [('discovery',original()),('pillow',mesh())]}
if __name__=='__main__':
 (root/'surfaces.json').write_text(json.dumps(export(),default=int,allow_nan=False))
