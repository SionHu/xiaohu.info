"""Color the optional HOT3D room scan with registered RGB frames."""
import argparse
import csv
import gzip
import json
from pathlib import Path
import warnings

import cv2
import numpy as np
from scipy.spatial.transform import Rotation

from evaluate_hot3d import pose,rows

def run(reference,rectified,alignment,output):
    config=json.loads(alignment.read_text())
    axes=np.asarray(config['axes'])
    anchor=np.asarray(config['anchorWorld'])
    shift=np.asarray(config['anchorScene'])
    with gzip.open(reference/'semidense_points.csv.gz','rt') as stream:
        point_map=np.array([[float(row[f'p{a}_world']) for a in 'xyz']
          for row in csv.DictReader(stream) if float(row['dist_std'])<.045])
    room=(point_map-anchor)@axes.T+shift
    allowed=np.all((room>[-1.1,-1.8,-.35])&(room<[2.2,1.4,2.5]),axis=1)
    vertices=point_map[allowed]
    room=room[allowed]
    grid=np.floor(room/.017).astype(int)
    _,j=np.unique(grid,axis=0,return_index=True)
    vertices=vertices[j]
    room=room[j]
    captures=sorted(int(row['timestamp[ns]']) for row in rows(reference/'masks/mask_good_exposure.csv') if row['stream_id']=='214-1')
    headset={int(row['timestamp[ns]']):row for row in rows(reference/'headset_trajectory.csv')}
    raw=next(c['T_Device_Camera'] for c in json.loads((reference/'camera_models.json').read_text()) if c['label']=='camera-rgb')
    cam_r=Rotation.from_quat(raw['quaternion_wxyz'],scalar_first=True)*Rotation.from_euler('z',-90,degrees=True)
    cam_t=np.array(raw['translation_xyz'])
    fx,fy,cx,cy=json.loads((rectified/'camera.json').read_text())['params']
    images=[]
    for filename in sorted((rectified/'input').glob('t*.jpg'))[::3]:
        t=float(filename.stem[1:])
        stamp=captures[int(np.floor(30*t+.5))]
        if stamp not in headset:
            continue
        r,p=pose(headset[stamp])
        R=(r*cam_r).inv()
        coords=R.apply(vertices-(r.apply(cam_t)+p))
        depths=coords[:,2]
        in_front=depths>.14
        pixels=np.rint(coords[:,:2]/np.where(in_front,depths,1)[:,None]*[fx,fy]+[cx,cy]).astype(int)
        inside=in_front&np.all(pixels>1,axis=1)&np.all(pixels<703,axis=1)
        ids=np.flatnonzero(inside)
        xy=pixels[ids]
        bucket=xy[:,0]//5+(xy[:,1]//5)*141
        near=np.full(141**2,np.inf)
        np.minimum.at(near,bucket,depths[ids])
        valid=depths[ids]<near[bucket]+.055
        ids=ids[valid]
        xy=xy[valid]
        sampled=np.full((len(room),3),np.nan,dtype='float32')
        img=cv2.cvtColor(cv2.imread(str(filename)),cv2.COLOR_BGR2RGB)
        sampled[ids]=img[xy[:,1],xy[:,0]]
        images.append(sampled)
    stack=np.array(images)
    good=np.isfinite(stack[:,:,0]).sum(axis=0)>=2
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',RuntimeWarning)
        rgb=np.nanmedian(stack[:,good],axis=0).astype('uint8')
    points=room[good]
    report=dict(kind='HOT3D MPS reference geometry and RGB colors',source='P0010_41c4c626',
                registeredColorViews=len(images),points=len(points),
                visualOnly=True,voxelM=.017,
                positions=np.round(points,4).reshape(-1).tolist(),colors=rgb.reshape(-1).tolist())
    output.write_text(json.dumps(report,separators=(',',':'))+'\n')
    print(f'Colored {len(points):,} measured scene points from {len(images)} RGB views.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('hot3d_reference','rectified_rgb','alignment','output'):
        p.add_argument(arg,type=Path)
    a=p.parse_args()
    run(a.hot3d_reference,a.rectified_rgb,a.alignment,a.output)
