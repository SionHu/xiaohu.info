"""Intact twin tray, SI units. Taper, fillets, flange and score gap estimated."""
import numpy as np, trimesh as tm, xml.etree.ElementTree as E
W,L,H=np.array([3.15,3.7,1.15])*.0254
def outline(w,l,r,y,z):
 p=[]
 for i in range(4):
  a=np.linspace(i*np.pi/2,(i+1)*np.pi/2,8)
  p.extend(np.c_[np.sign(np.cos(a.mean()))*(w/2-r)+r*np.cos(a),y+np.sign(np.sin(a.mean()))*(l/2-r)+r*np.sin(a),a*0+z])
 return np.array(p)
def parts():
 for i in [-1,1]:
  y=i*L/4
  yield 'cup'+str(i),np.vstack([outline(W-.016,L/2-.013,.009,y,-H/2),outline(W-.006,L/2-.005,.012,y,H/2-.0016)])
  yield 'rim'+str(i),np.vstack([outline(W,L/2-.0006,.012,y+i*.0003,z) for z in [H/2-.0016,H/2]])
 yield 'bridge',tm.creation.box([W-.025,.0012,.0012]).vertices+[0,0,H/2-.0006]
def attach(root,b,name,mass):
 for key,v in parts():
  k=name+key
  E.SubElement(root.find('asset'),'mesh',name=k,vertex=' '.join(map(str,v.ravel())))
  E.SubElement(b,'geom',name=k,type='mesh',mesh=k,mass=str(mass*(.46 if 'cup' in key else .039 if 'rim' in key else .002)),friction='.35 .0005 .0001',solref='.004 1',condim='4',contype='1',conaffinity='7')
def mask(cfg,out):
 import json
 pts=[]
 for sign in (-1,1):
  for pocket in (-1,1):
   for y in np.linspace(-.008,.008,9):
    for z in np.linspace(-.007,.009,7):
     slope=.005/(H-.0016)
     x=W/2-.008+slope*(z+H/2)
     n=np.array([sign,0,-slope]);n/=np.linalg.norm(n)
     pts.append(np.r_[sign*x,pocket*L/4+y,z,n].round(7).tolist())
 info=dict(surface='opposing long walls',frame='tray center, Z up',units='meters',columns=['x','y','z','nx','ny','nz'],samples=pts)
 (out/'mask.json').write_text(json.dumps(info))
 cfg['mask']=dict(surface=info['surface'],samples=len(pts))

def visual(out):
 from PIL import Image
 from trimesh.visual.material import PBRMaterial
 import hashlib,json
 src=out/'front.jpg'
 pick=json.loads((out/'selection.json').read_text())['selected']['front']
 assert hashlib.sha256(src.read_bytes()).hexdigest()==pick['sha256']
 import cv2
 image=cv2.imread(str(src))
 blue=cv2.inRange(cv2.cvtColor(image,cv2.COLOR_BGR2HSV),(85,95,100),(120,255,255))
 boundary=max(cv2.findContours(blue,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0],key=cv2.contourArea)
 u,v0,w,h=cv2.boundingRect(boundary)
 if not .72<w/h<1 or w<image.shape[1]*.4:raise ValueError('Unrecognized twin tray silhouette')
 scene=tm.Scene()
 for key,v in parts():
  m=tm.convex.convex_hull(v)
  if key.startswith('rim'):
   # Split the lid from its edge so that no brand text stretches down the side.
   top=m.face_normals[:,2]>.999
   lid=m.submesh([top],append=True)
   m=m.submesh([~top],append=True)
   x,y,_=lid.vertices.T
   coords=np.c_[u+w*(.5+x/W),v0+h*(.5-y/L)]
   # Anchor each rim vertex just inside the detected foil boundary.
   middle=np.array([u+w/2,v0+h*(.25 if y.mean()>0 else .75)])
   for point in coords:
    for _ in range(40):
     if cv2.pointPolygonTest(boundary,tuple(point),True)>=6:break
     point+=.015*(middle-point)
   uv=coords/image.shape[1::-1];uv[:,1]=1-uv[:,1]
   lid.visual=tm.visual.TextureVisuals(uv=uv,material=PBRMaterial(baseColorTexture=Image.open(src),metallicFactor=0.,roughnessFactor=.46))
   scene.add_geometry(lid,geom_name='foil'+key)
  color=[55,60,69,255] if key.startswith('cup') else [9,149,198,255]
  m.visual=tm.visual.TextureVisuals(material=PBRMaterial(baseColorFactor=color,roughnessFactor=.54,metallicFactor=0.))
  scene.add_geometry(m,geom_name=key)
 scene.apply_transform(tm.transformations.rotation_matrix(-np.pi/2,[1,0,0]))
 assert np.allclose(scene.extents,[W,H,L])
 scene.export(out/'tray.glb')
if __name__=='__main__':
 from pathlib import Path
 visual(Path(__file__).resolve().parents[1]/'petites')
