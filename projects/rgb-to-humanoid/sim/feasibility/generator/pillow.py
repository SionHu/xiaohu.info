"""P062 candidate. Dimensions in m, including the original 4 mm contact radius."""
from itertools import permutations
import numpy as np

def mesh():
 shape=(5,3,7)
 points=[];tets=[]
 for i,j,k in np.ndindex(shape):
  u=(i-2)/2;v=j-1
  # Cross sections narrow from the flared ends into the pillow.
  w=[92,82,76,76,76,82,92][k]
  depth=[9,24,34,35,34,24,9][k]
  z=[4,44,108,172.6,237.2,301.2,341.2][k]
  rounded=[.015,.065,.115,.115,.115,.065,.015][k]
  points.append([u*w*(1-rounded*abs(v)*u*u),v*depth*(1-.38*u*u),z])
  if i==4 or j==2 or k==6:continue
  # Reflect the decomposition at symmetry planes. Adjacent cells share face diagonals.
  step=np.array([1 if i<2 else -1,1 if j<1 else -1,1 if k<3 else -1])
  for perm in permutations(range(3)):
   a=np.array([i,j,k])+(step<0)
   tet=[np.ravel_multi_index(tuple(a),shape)]
   for axis in perm:
    a[axis]+=step[axis]
    tet.append(np.ravel_multi_index(tuple(a),shape))
   tets.append(tet)
 return np.array(points)*.001,tets

def reinforce(m):
 # Scale full element tensors, preserving Poisson ratio. Reinforcement is a hypothesis.
 elem=m.flex_elem.reshape(-1,4)
 ends=np.any(np.isin(elem%7,[0,6]),axis=1)
 assert m.flex_stiffness.size==24*len(elem)
 m.flex_stiffness.reshape(-1,24)[ends]*=3
