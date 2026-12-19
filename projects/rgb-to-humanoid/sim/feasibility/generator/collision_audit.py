"""Project compiled contact primitives along the front and side at rest."""
from packaged import make,packages,mj,np
from catalog_gate import require
import cv2
def geometry(sku):
 m,_=make(sku,'dex1',0)
 d=mj.MjData(m);mj.mj_forward(m,d)
 shapes=[]
 for i in np.flatnonzero(m.geom_contype==1):
  require(np.allclose(d.geom_xmat[i],np.eye(3).flatten()),'Unexpected rest orientation')
  kind={int(mj.mjtGeom.mjGEOM_CYLINDER):'cylinder',int(mj.mjtGeom.mjGEOM_BOX):'box'}[m.geom_type[i]]
  a,b,c=m.geom_size[i]
  half=[a,a,b] if kind=='cylinder' else [a,b,c]
  shapes.append(dict(type=kind,center=d.geom_xpos[i].tolist(),half=half,link=int(m.geom_bodyid[i]-m.body('item').id)))
 return shapes
def project(sku,image,axis):
 # Mesh orthographic frustum uses 1.08 times the maximum package dimension.
 n=image.shape[0];scale=n/(1.08*packages[sku]['height'])
 mask=np.zeros((n,n),np.uint8)
 for shape in geometry(sku):
  x,y,z=shape['center'];w,d,h=shape['half']
  u,v=n/2+scale*(x if axis==0 else y),n/2+scale*(packages[sku]['height']/2-z)
  rx,ry=(w if axis==0 else d)*scale,h*scale
  cv2.rectangle(mask,(round(u-rx),round(v-ry)),(round(u+rx),round(v+ry)),1,-1)
 a=image[:,:,3]>128
 return round(float((a&mask).sum()/(a|mask).sum()),4)
