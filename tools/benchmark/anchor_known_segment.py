"""Recover metric scale from one measured stationary edge in RGB views."""
import argparse
import json
from pathlib import Path

import numpy as np
import pycolmap

from reconstruct_carton import rigid,triangulate

def run(model_path,observations,length_m,output):
    if length_m<=0:
        raise ValueError('Reference length must be positive.')
    model=pycolmap.Reconstruction(model_path)
    frames={frame.name:frame for frame in model.images.values() if frame.has_pose}
    manual=json.loads(observations.read_text())
    points=[]
    for image,pixels in manual.items():
        if image not in frames:
            continue
        if np.asarray(pixels).shape!=(2,2):
            raise ValueError(f'{image} needs two ordered pixel coordinates.')
        pose=frames[image]
        points.append((pixels,rigid(pose),model.cameras[pose.camera_id]))
    if len(points)<6:
        raise ValueError('Use at least six calibrated RGB views. Mark the same two stationary endpoints in order.')
    def solve(groups):
        return np.array([triangulate([(p[i],rt,c) for p,rt,c in groups]) for i in range(2)])
    fit=[p for i,p in enumerate(points) if i%4!=2]
    heldout=[p for i,p in enumerate(points) if i%4==2]
    endpoints=solve(fit)
    reference=endpoints.mean(axis=0)
    centers=np.array([-r.T@t for _,(r,t),_ in fit])
    directions=centers-reference
    directions/=np.linalg.norm(directions,axis=1)[:,None]
    max_baseline=float(np.degrees(np.arccos(np.min(np.clip(directions@directions.T,-1,1)))))
    if max_baseline<5:
        raise ValueError(f'Measured edge baseline {max_baseline:.1f}° is too small. Add sideways camera motion.')
    distance=np.linalg.norm(endpoints[1]-endpoints[0])
    if not np.isfinite(distance) or distance<1e-6:
        raise ValueError('The marked endpoints could not be triangulated.')
    scale=length_m/distance
    check=[]
    for pixels,(r,t),camera in heldout:
        target=camera.img_from_cam(endpoints@r.T+t)
        if target is not None:
            check.extend(np.linalg.norm(target-pixels,axis=1))
    if not check:
        raise ValueError('The fitted edge was behind the camera in the holdout views.')
    scale_jackknife=np.array([length_m/np.linalg.norm(np.diff(solve(fit[:i]+fit[i+1:]),axis=0))
                              for i in range(len(fit))])
    p95=float(np.percentile(check,95))
    scale_spread=float(np.ptp(scale_jackknife)/scale)
    result=dict(measuredLengthM=length_m,scaleMPerSfmUnit=scale,edgeMidpointSfm=reference.tolist(),
                checks=dict(fittingViews=len(fit),heldOutViews=len(heldout),baselineDeg=round(max_baseline,2),
                            heldOutP95Px=round(p95,2),relativeJackknifeScaleSpread=round(scale_spread,4),
                            passesAnchorSanity=bool(p95<3 and scale_spread<.05)),
                note='The edge defines scale and origin. Scene vertical and robot-frame alignment require additional geometry or calibration.',
                cameraCentersM={name:(scale*(img.projection_center()-reference)).round(7).tolist() for name,img in frames.items()})
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result['checks'],indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('rgb_sfm_model',type=Path)
    p.add_argument('edge_pixels',type=Path,help='JSON object mapping frame filename to two ordered UV endpoints.')
    p.add_argument('output',type=Path)
    p.add_argument('--length-m',type=float,required=True)
    a=p.parse_args()
    run(a.rgb_sfm_model,a.edge_pixels,a.length_m,a.output)
