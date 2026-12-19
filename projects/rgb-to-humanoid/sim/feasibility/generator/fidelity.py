"""Reject missing or incompatible product views before enabling simulation."""
from catalog_gate import root,read,require
from pathlib import Path
import subprocess,sys,tempfile,json,hashlib
import cv2,numpy as np
from mesh_gate import inputs,approved
from collision_audit import geometry,project,packages
# W, D, H in mm. Distinguish photographed contents from loose wrapper shipping bounds.
expected={'p046':[132,79,183],'p010':[96,96,298],'p062':[192,78,345.2],'p123':[204,116,318],'beef-profile':[66.04,66.04,36.83]}
def crop(im):
 require(im is not None,'Unreadable product view')
 fg=im[:,:,3]>128 if im.shape[2]==4 else np.min(im[:,:,:3],axis=2)<225
 # Close short gaps between the white label and a white studio background.
 if im.shape[2]!=4:
  r=max(3,int(max(im.shape)*.02)|1)
  fg=cv2.morphologyEx(fg.astype(np.uint8),cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(r,r)))
 mask=np.zeros(fg.shape,np.uint8)
 loops,_=cv2.findContours(fg.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
 require(bool(loops),'Empty product mask')
 cv2.drawContours(mask,[max(loops,key=cv2.contourArea)],-1,1,-1)
 x,y,w,h=cv2.boundingRect(mask)
 require(min(w,h)>=40,'Insufficient image resolution')
 s=256/max(w,h)
 def fit(a):
  b=cv2.resize(a[y:y+h,x:x+w],(round(w*s),round(h*s)),interpolation=cv2.INTER_AREA)
  r,c=b.shape[:2];top=(256-r)//2;left=(256-c)//2
  return cv2.copyMakeBorder(b,top,256-r-top,left,256-c-left,cv2.BORDER_CONSTANT)
 return fit(im[:,:,:3]),fit(mask).astype(bool)
def score(photo,render):
 a,m=crop(photo);b,n=crop(render)
 overlap=m&n
 require(overlap.any(),'No overlapping pixels')
 iou=float(overlap.sum()/(m|n).sum())
 mae=float(np.abs(cv2.GaussianBlur(a,(15,15),4).astype(float)-cv2.GaussianBlur(b,(15,15),4))[overlap].mean()/255)
 return round(iou,4),round(mae,4)
def inspect(base,tmp):
 subprocess.run(['node',str(root/'generator/render_views.mjs'),base,str(tmp)],check=True)
 report={}
 for row in read(root/'inventory.json')['items']:
  name=row['id'];dims=read(tmp/(name+'.json'));views={}
  for side,source in row['views'].items():
   if side not in ['front','back','left','right','top','bottom']:continue
   actual=cv2.imread(str(tmp/(name+'-'+side+'.png')),-1)
   ref=cv2.imread(str(root/name/source['file']),-1)
   iou,err=score(ref,actual)
   views[side]={'silhouetteIoU':iou,'colorMAE':err}
  delta=float(np.max(abs(np.array(dims)/expected[name]-1)))
  report[name]=dict(views=views,dimensionsMm=np.round(dims,2).tolist(),maxRelativeError=round(delta,4))
  if name in packages:
   report[name]['collisionIoU']={side:project(name,cv2.imread(str(tmp/(name+'-'+side+'.png')),-1),i) for i,side in enumerate(['front','right'])}
   report[name]['shapes']=geometry(name)
  report[name]['signature']=inputs(row)
  report[name]['sourceHashes']={k:v['sha256'] for k,v in row['views'].items()}
  print(name,views,report[name].get('collisionIoU'),flush=True)
 return report
def enforce(report):
 require(set(report)==set(expected),'Incomplete catalog render')
 for sku,row in report.items():
  if sku in packages:require(min(row['collisionIoU'].values())>=.85,sku+' collision projection mismatch')
  require(row['maxRelativeError']<=.06,sku+' size mismatch')
  require('front' in row['views'] and (sku=='beef-profile' or 'back' in row['views']),sku+' missing views')
  for view,m in row['views'].items():
   require(m['silhouetteIoU']>=.8 and m['colorMAE']<=.20,sku+' '+view+' view needs review')
if __name__=='__main__':
 with tempfile.TemporaryDirectory() as tmp:
  report=inspect(sys.argv[1],Path(tmp))
  enforce(report)
  if '--record' not in sys.argv:
   for sku,r in report.items():
    baseline=approved(sku)
    for view,val in r['views'].items():
     for metric,m in val.items():
      require(abs(baseline['views'][view][metric]-m)<.02,'Render drift '+sku+' '+view)
  if '--record' in sys.argv:(root/'fidelity.json').write_text(json.dumps(report,indent=1)+'\n')
