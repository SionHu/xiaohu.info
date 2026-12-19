"""Extract pinned right-hand meshes and dynamics from unitree_ros. Offline after import."""
from pathlib import Path
import hashlib,json,sys,xml.etree.ElementTree as ET
import numpy as np
from scipy.spatial.transform import Rotation
base=Path(__file__).resolve().parent
rev='37e8cf528f1e2bded0cd615b63b7b66b6881b3cc'
def xyz(o,key):
 return np.fromstring(o.get(key,'0 0 0'),sep=' ')
def transform(j):
 o=j.find('origin');t=np.eye(4)
 if o is not None:
  t[:3,:3]=Rotation.from_euler('xyz',xyz(o,'rpy')).as_matrix()
  t[:3,3]=xyz(o,'xyz')
 return t
def digest(p):
 d=p.read_bytes();return hashlib.sha1(b'blob '+str(len(d)).encode()+b'\0'+d).hexdigest()
def extract(n,path,src,hashes):
 assert digest(path)==hashes['robots/'+src]
 ur=ET.parse(path)
 out=dict(revision=rev,source=src,links=[],limits={})
 queue=[('right_wrist_yaw_link','wrist',np.eye(4))]
 for link,parent,t in queue:
  node=ur.find(f'link[@name="{link}"]')
  a=node.find('inertial')
  if a is not None:
   inertia=a.find('inertia')
   matrix=[[float(inertia.get('i'+''.join(sorted([i,j])))) for j in 'xyz'] for i in 'xyz']
   visual=node.find('visual')
   file=visual.find('geometry/mesh').get('filename')
   checksum=hashes['robots/'+src.split('/')[0]+'/'+file]
   if n=="brainco" and link=="right_wrist_yaw_link":file="meshes/right_wrist_yaw_link_5010.STL"
   assert digest(base.parents[1]/file)==checksum,(n,file,checksum)
   out['links'].append(dict(name=link,body=parent,file=file.split('/')[-1],sha=checksum,pose=(t@transform(visual)).tolist(),mass=float(a.find('mass').get('value')),inertia=matrix,com=(t@transform(a)).tolist()))
  for j in ur.findall('joint'):
   if j.find('parent').get('link')!=link:continue
   child=j.find('child').get('link')
   if child=='right_hand_palm_link' or child.endswith('_tip'):
    queue.append((child,parent,t@transform(j)));continue
   lim=j.find('limit')
   if lim is not None:
    row={k:float(lim.get(k)) for k in ('lower','upper','effort','velocity')}
    if j.find('mimic') is not None:row['mimic']=j.find('mimic').attrib
    out['limits'][j.get('name')]=row
   queue.append((child,child,np.eye(4)))
 return out
if __name__=='__main__':
 tree=json.load(open(sys.argv[1]));assert tree['sha']==rev
 hashes={i['path']:i['sha'] for i in tree['tree']}
 data={n:extract(n,Path(path),src,hashes) for (n,src),path in zip([('dex1','g1_description/g1_29dof_mode_15_with_dex1_1.urdf'),('dex3','g1_description/g1_29dof_with_hand.urdf'),('brainco','g1_with_brainco_hand/g1_29dof_mode_15_brainco_hand.urdf')],sys.argv[2:],strict=True)}
 (base.parent/'hands.json').write_text(json.dumps(data,indent=2)+'\n')
