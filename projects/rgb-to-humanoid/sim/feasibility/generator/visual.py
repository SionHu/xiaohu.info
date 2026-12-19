"""Build the visual asset in metres, Y up, from the package profile and source photograph."""
from pathlib import Path
import numpy as np,trimesh as tm
from PIL import Image
from trimesh.visual.material import PBRMaterial
import sys
root=Path(__file__).resolve().parent.parent/(sys.argv[1] if len(sys.argv)>1 else 'beef-profile')
scene=tm.Scene()
def metal(name,v,f,color=(202,158,79,255)):
 m=tm.Trimesh(v,f,process=True)
 m.fix_normals(multibody=True)
 m.visual=tm.visual.TextureVisuals(material=PBRMaterial(baseColorFactor=color,metallicFactor=.56,roughnessFactor=.32,doubleSided=True))
 scene.add_geometry(m,geom_name=name)
def ring(name,p):
 m=tm.creation.revolve(p,sections=160)
 metal(name,m.vertices,m.faces)
# Radius and height above the base in mm. Hidden geometry is estimated.
ring('Can body',[(0,1.05),(26.9,1.05),(27.4,.95),(28,.2),(28.35,0),(29.8,0),(30.05,.14),(30.2,.38),(30.2,.7),(31.1,1.03),(31.35,1.2),(31.35,34.2),(32,34.62),(32.28,35.1),(31.25,35.63),(30.5,35.63),(29.9,35.38),(29.65,35.10),(29.25,35.10),(28.95,35.52),(27.8,35.52),(27.35,35.28),(26.9,35.26),(26.6,35.5),(24.8,35.5),(24.3,35.08),(23.6,34.96),(0,34.96)])
def ellipse(name,x,y,z,rx,ry,w,thick):
 a=np.linspace(0,np.pi*2,121)[:-1];v=[];f=[]
 for r,d in [(0,0),(0,thick),(w,thick),(w,0)]:
  v.extend(np.c_[x+(rx-r)*np.cos(a),y+(ry-r)*np.sin(a),a*0+z+d])
 for j in range(4):
  for i in range(120):
   k=(i+1)%120;l=(j+1)%4
   A,B,C,D=j*120+i,j*120+k,l*120+k,l*120+i
   f.extend([[A,B,C],[A,C,D]])
 metal(name,v,f)
a=np.linspace(0,2*np.pi,21)
ring('Rolled seam',np.c_[32.02+np.cos(a),35.83+np.sin(a)])
ellipse('Pull ring',0,6,35.25,10.5,12.8,3.3,.85)
ellipse('Scored opening',0,0,34.96,22.2,22.2,.28,.14)
for name,r,y,z,height,sx in [('Bridge',4,-7,35.06,.83,1.9),('Pin',2.1,-6.5,35.76,.57,1),('Fulcrum',3.8,-10.8,35.06,.55,1.35)]:
 m=tm.creation.cylinder(r,height,sections=60);m.vertices[:,0]*=sx;m.apply_translation([0,y,z]);metal(name,m.vertices,m.faces)
# Cylindrical UV sectors. Directly sample the original files without baking or mirroring.
import json, hashlib
spec=json.loads((root/'label.json').read_text())
materials={}
for file,checksum in spec['sha256'].items():
 path=root/file
 if hashlib.sha256(path.read_bytes()).hexdigest()!=checksum:
  raise ValueError(f'Review the changed artwork and UV calibration for {file}')
 materials[file]=PBRMaterial(baseColorTexture=Image.open(path),metallicFactor=0.,roughnessFactor=.62,doubleSided=True)
start=edge=spec['sectors'][0]['degrees'][0]
for sector in spec['sectors']:
 name=sector['name']
 lo,hi=sector['degrees']
 if lo!=edge or hi<=lo:raise ValueError(f'Gap or overlap at {name}')
 edge=hi
 material=materials[sector['image']]
 v=[];f=[];uv=[]
 for j,t in enumerate(np.linspace(*np.radians([lo,hi]),161)):
  x,y=np.sin(t),np.cos(t)
  for k,z in enumerate([3.05,31.4]):
   v.append([31.39*x,-31.39*y,z])
   u=210+(179+5*k)*x/(1-.065*y)
   py=(301+38*y) if k==0 else (136+27*y)
   if sector.get('projection')=='photo':
    uv.append((u/420,1-py/420))
   else:
    left,top,right,bottom=sector['rect'] # origin at top left, 480-unit reference
    uv.append(((left+(right-left)*j/160)/480,1-(bottom if k==0 else top)/480))
   if not all(0<=q<=1 for q in uv[-1]):raise ValueError(name)
  i=j*2
  if j:f.extend([[i-2,i,i+1],[i-2,i+1,i-1]])
 m=tm.Trimesh(v,f,process=False);m.visual=tm.visual.TextureVisuals(uv=uv,material=material);scene.add_geometry(m,geom_name=name)
if edge-start!=360:raise ValueError("Incomplete label")
scene.apply_transform(tm.transformations.rotation_matrix(-np.pi/2,[1,0,0])@tm.transformations.translation_matrix([0,0,-18.415]))
scene.apply_scale(.001)
assert np.allclose(scene.extents,[.06604,.03683,.06604])
scene.export(root/'can.glb')
print(scene.extents)
