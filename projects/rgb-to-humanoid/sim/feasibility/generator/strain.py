import ctypes as ct, numpy as np
from pathlib import Path
from functools import lru_cache
@lru_cache(None)
def kernel():
 f=ct.CDLL(str(Path(__file__).resolve().with_name('libstrain.so'))).update
 f.argtypes=[ct.c_int]+[ct.c_void_p]*6+[ct.c_double]
 f.restype=ct.c_double
 return f
class Material:
 def __init__(self,m,d,scale):
  self.f=kernel()
  ids=m.flex_vertbodyid
  rest=m.body_pos[ids].copy()
  tet=m.flex_elem.reshape(-1,4)
  a=rest[tet]
  inv=np.ascontiguousarray(np.linalg.inv((a[:,1:]-a[:,:1]).transpose(0,2,1)))
  q=d.qpos[-3*len(ids):]
  assert np.allclose(rest+q.reshape(-1,3),d.flexvert_xpos)
  self.k=m.flex_stiffness
  self.base=self.k.copy()
  self.arrays=(tet,rest,q,inv,self.base,self.k)
  self.args=(len(tet),*[x.ctypes.data for x in self.arrays],scale)
  self.low=1.
  self.tick()
 def tick(self):
  self.low=min(self.low,self.f(*self.args))
 def reset(self):self.k[:]=self.base

def instrument(step,scale,values):
 mat=None
 def advance(m,d,nstep=1):
  nonlocal mat
  if d.time==0:mat=Material(m,d,scale)
  for _ in range(nstep):
   step(m,d)
   mat.tick()
  if d.time>3.70099:
   values.append(mat.low)
   mat.reset()
 return advance
