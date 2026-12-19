"""Compile the can envelope and a hand-independent surface mask."""
import numpy as np,trimesh,json
def compile_can(cfg,out):
 r,h=cfg['diameter_mm']/2000,cfg['height_mm']/1000
 if not (.005<r<.085 and .005<h<.10):raise ValueError('Outside supported can rig')
 mesh=trimesh.creation.cylinder(radius=r,height=h,sections=128)
 assert mesh.is_watertight and np.allclose(mesh.extents,[2*r,2*r,h])
 if cfg.get('geometry')!='profile':mesh.export(out/'can.obj')
 if cfg.get('geometry')=='profile':r=cfg['wall_mm']/2000
 points=[]
 for theta in np.arange(0,360,5):
  n=np.array([np.cos(np.deg2rad(theta)),np.sin(np.deg2rad(theta)),0])
  for z in np.linspace(-.375*h,.375*h,7):
   points.append(np.r_[r*n+[0,0,z],n].round(7).tolist())
 mask=dict(surface='sidewall',heightFraction=.75,frame='can center, Z up',units='meters',columns=['x','y','z','nx','ny','nz'],samples=points)
 (out/'mask.json').write_text(json.dumps(mask,separators=(',',':')))
 cfg['mask']={'surface':'sidewall','heightFraction':mask['heightFraction'],'samples':len(points)}
