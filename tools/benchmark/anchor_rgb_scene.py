"""Anchor RGB-only structure from motion in meters using a measured AprilTag."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
import pycolmap

def triangulate(obs):
    matrix=[]
    for pose, uv in obs:
        p=pose.matrix()
        matrix.extend([p[0]-uv[0]*p[2],p[1]-uv[1]*p[2]])
    solution=np.linalg.svd(np.asarray(matrix))[2][-1]
    if abs(solution[3])<1e-9:
        raise ValueError('This tag track has insufficient camera translation.')
    return solution[:3]/solution[3]

def fit_similarity(source,target):
    source,target=np.asarray(source),np.asarray(target)
    source_mean,target_mean=np.mean(source,axis=0),np.mean(target,axis=0)
    a,b=source-source_mean,target-target_mean
    u,s,v=np.linalg.svd(b.T@a)
    signs=np.ones(3)
    if np.linalg.det(u@v)<0:
        signs[-1]=-1
    rotation=u@np.diag(signs)@v
    scale=np.dot(s,signs)/np.sum(a*a)
    return scale,rotation,target_mean-scale*rotation@source_mean

def run(reconstruction,images,tag_id,side,output):
    if side<=0:
        raise ValueError('Tag border width must be positive and measured in meters.')
    model=pycolmap.Reconstruction(reconstruction)
    dictionary=cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
    settings=cv2.aruco.DetectorParameters()
    settings.cornerRefinementMethod=cv2.aruco.CORNER_REFINE_SUBPIX
    detector=cv2.aruco.ArucoDetector(dictionary,settings)
    tracks=[]
    for frame in sorted(model.images.values(),key=lambda frame:frame.name):
        if not frame.has_pose:
            continue
        image=cv2.imread(str(images/frame.name),cv2.IMREAD_GRAYSCALE)
        if image is None:
            continue
        corners,ids,_=detector.detectMarkers(image)
        matches=np.flatnonzero(ids.ravel()==tag_id) if ids is not None else []
        if len(matches)!=1:
            continue
        px=corners[matches[0]][0].astype(float)
        camera=model.cameras[frame.camera_id]
        uv=np.array([camera.cam_from_img(p) for p in px])
        if uv.shape==(4,2):
            tracks.append((frame,camera,px,uv))
    if len(tracks)<6:
        raise ValueError('Need at least six registered frames that see one stationary tag from different positions.')
    heldout=[entry for i,entry in enumerate(tracks) if i%4==2]
    fitting=[entry for i,entry in enumerate(tracks) if i%4!=2]
    center=np.asarray([entry[0].projection_center() for entry in fitting])
    corner_world=np.array([triangulate([(f.cam_from_world(),uv[k]) for f,_,_,uv in fitting]) for k in range(4)])
    tag_world_center=corner_world.mean(axis=0)
    camera_vectors=center-tag_world_center
    camera_vectors/=np.linalg.norm(camera_vectors,axis=1)[:,None]
    baselines=np.degrees(np.arccos(np.clip(camera_vectors@camera_vectors.T,-1.,1.)))
    baseline_angle=float(np.max(baselines))
    if baseline_angle<5:
        raise ValueError(f'Tag viewpoint baseline is only {baseline_angle:.1f}°. Walk sideways around the stationary tag.')
    d=side/2
    coordinates=np.array([[-d,d,0],[d,d,0],[d,-d,0],[-d,-d,0]])
    scale,rotation,translation=fit_similarity(corner_world,coordinates)
    transformed=scale*corner_world@rotation.T+translation
    errors=np.linalg.norm(transformed-coordinates,axis=1)*1000
    pixel_errors=[]
    for frame,camera,pixel,_ in heldout:
        transform=frame.cam_from_world()
        r=transform.rotation.matrix()
        t=np.asarray(transform.translation)
        projections=camera.img_from_cam(corner_world@r.T+t)
        if projections is not None:
            pixel_errors.extend(np.linalg.norm(projections-pixel,axis=1))
    if not pixel_errors:
        raise ValueError('No held-out tag checks had positive depth.')
    p95=float(np.percentile(pixel_errors,95))
    eps=float(np.max(errors))
    camera_to_metric={}
    for frame in model.images.values():
        if not frame.has_pose:
            continue
        r=frame.cam_from_world().rotation.matrix().T
        camera_to_metric[frame.name]=dict(
            cameraToTagRotation=(rotation@r).round(9).tolist(),
            cameraCenterTagM=(scale*rotation@frame.projection_center()+translation).round(7).tolist())
    report=dict(
        tag=dict(family='AprilTag 36h11',id=tag_id,measuredBorderWidthM=side),
        sfmToTag=dict(scaleMPerUnit=scale,rotation=rotation.tolist(),translationM=translation.tolist()),
        checks=dict(fittingViews=len(fitting),heldOutViews=len(heldout),largestViewingBaselineDeg=round(baseline_angle,2),
                    cornerFitMaxMm=round(eps,2),heldOutCornerP95Px=round(p95,2),
                    passesAnchorSanity=bool(eps<5 and p95<3)),
        cameras=camera_to_metric,
    )
    output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report['checks'],indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    p=parser
    p.add_argument('rgb_sfm_model',type=Path)
    p.add_argument('images',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--tag-id',type=int,required=True)
    p.add_argument('--tag-width-m',type=float,required=True)
    args=p.parse_args()
    run(args.rgb_sfm_model,args.images,args.tag_id,args.tag_width_m,args.output)
