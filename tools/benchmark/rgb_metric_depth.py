"""Test an RGB-only metric-depth prior on manually identified surface points."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
import torch
from moge.model.v2 import MoGeModel

def main(source_dir, landmark_path, checkpoint, output, focal, device):
    labels=json.loads(landmark_path.read_text())
    pixels={t:('pickup',xy) for t,xy in labels['pickup_top_center'].items()}
    pixels.update({t:('placement',xy) for t,xy in labels['placed_front_center'].items()})
    pixels.update({t:('moving',np.mean(quad,axis=0)) for t,quad in labels['front_face'].items()})
    frame_size=704
    intrinsics=np.array([[focal,0,frame_size/2],[0,focal,frame_size/2],[0,0,1.]],dtype=float)
    distortion=np.zeros(4)
    mapx,mapy=cv2.fisheye.initUndistortRectifyMap(intrinsics,distortion,np.eye(3),intrinsics,
                                                (frame_size,frame_size),cv2.CV_32FC1)
    fov=np.degrees(2*np.arctan(frame_size/2/focal))
    model=MoGeModel.from_pretrained(str(checkpoint)).to(device).eval()
    output.mkdir(parents=True,exist_ok=True)
    points=[]
    for time,(kind,pixel) in sorted(pixels.items()):
        img=cv2.imread(str(source_dir/f't{time}.jpg'))
        if img is None:
            continue
        _,_,channels=img.shape
        if img.shape[:2]!=(frame_size,frame_size) or channels!=3:
            raise ValueError('Expected 704 by 704 source frames.')
        image=cv2.remap(img,mapx,mapy,cv2.INTER_LINEAR)
        tensor=torch.from_numpy(cv2.cvtColor(image,cv2.COLOR_BGR2RGB)).to(device=device,dtype=torch.float32).permute(2,0,1)/255
        with torch.inference_mode():
            prediction=model.infer(tensor,fov_x=fov,resolution_level=5,use_fp16=False)
        depth=prediction['depth'].cpu().numpy()
        point_map=prediction['points'].cpu().numpy()
        rect=cv2.fisheye.undistortPoints(np.asarray(pixel,dtype=float).reshape(1,1,2),intrinsics,distortion,P=intrinsics).ravel()
        x,y=np.round(rect).astype(int)
        box=point_map[max(0,y-4):y+5,max(0,x-4):x+5].reshape(-1,3)
        valid=box[np.isfinite(box).all(axis=1)]
        point=np.median(valid,axis=0) if len(valid) else None
        if point is None:
            continue
        points.append(dict(kind=kind,time=float(time),surfaceCameraM=point.round(6).tolist(),
                           depthPatchRangeM=np.round(np.percentile(valid[:,2],[10,90]),4).tolist()))
        np.savez_compressed(output/f'depth-{time}.npz',depth=depth)
        print(points[-1],flush=True)
    (output/'surface-depth.json').write_text(json.dumps(
        dict(method='MoGe-2 vits-normal after rectifying fisheye RGB with fixed focal prior',points=points),indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for path in ('frames','landmarks','checkpoint','output'):
        p.add_argument(path,type=Path)
    p.add_argument('--focal',type=float,default=315)
    p.add_argument('--device',default='cpu')
    a=p.parse_args()
    main(a.frames,a.landmarks,a.checkpoint,a.output,a.focal,a.device)
