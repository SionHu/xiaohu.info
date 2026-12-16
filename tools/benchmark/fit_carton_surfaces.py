"""Estimate carton centers from visible roof or broad face points in RGB."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
import pycolmap

ROOF={
    '6.75': [[411.5,427.3],[423.8,428.7],[435.8,435.5],[403.7,449.3],[418.5,454.5],[427.7,459.7]],
    '7.00': [[416.0,446.3],[430.0,448.0],[440.5,455.3],[405.8,471.7],[421.2,475.3],[436.5,480.0]],
    '7.25': [[431.7,461.0],[445.7,463.8],None,[421.0,486.8],[435.3,491.5],None],
}
FACE={
    '16.25':[[400,484],[428,472],[388,421],[365,430]],
    '16.50':[[398,486],[425,477],[383,423],[362,432]],
    '16.75':[[389,494],[415,482],[371,428],[348,438]],
    '17.00':[[384,500],[411,486],[369,433],[345,442]],
}

def estimate_camera_point(camera, model, pixels):
    visible=np.array([x is not None for x in pixels])
    normalized=np.array([camera.cam_from_img(np.asarray(x,dtype=float)) for x in pixels if x is not None])
    surface=np.asarray(model)[visible]
    result=cv2.solvePnPGeneric(surface,normalized,np.eye(3),None,flags=cv2.SOLVEPNP_SQPNP)
    if not result[0]:
        return None
    candidates=[]
    for rotation,position in zip(result[1],result[2]):
        xyz=cv2.Rodrigues(rotation)[0]
        p=position.ravel()
        projected=camera.img_from_cam(surface@xyz.T+p)
        if projected is None or not np.all(np.isfinite(projected)):
            continue
        error=np.linalg.norm(projected-np.array([x for x in pixels if x is not None]),axis=1)
        candidates.append((np.sqrt(np.mean(error**2)),p,projected))
    if not candidates:
        return None
    return min(candidates,key=lambda x:x[0])

def main(camera_dir, frozen, output, rectified_marks=None, length=.174):
    track=pycolmap.Reconstruction(camera_dir/'camera-model')
    camera=next(iter(track.cameras.values()))
    estimate=json.loads(frozen.read_text())
    # Geometry priors from RGB interpretation and generic carton dimensions.
    x,y,z=np.array([.067,.070,length])/2
    marks=json.loads(rectified_marks.read_text()) if rectified_marks else {}
    roof=[[-x,-y,z-.023],[0,-y,z],[x,-y,z-.023],
          [-x,y,z-.023],[0,y,z],[x,y,z-.023]]
    face=[[-x,-y,-z],[x,-y,-z],[x,-y,z-.014],[-x,-y,z-.014]]
    points=[]
    for kind,observations,geometry in [('pickup',marks.get('surfaceRoof',ROOF),roof),('placement',marks.get('surfaceFace',FACE),face)]:
        for time,pixels in observations.items():
            result=estimate_camera_point(camera,geometry,pixels)
            if result is None:
                continue
            error,p,projected=result
            points.append(dict(kind=kind,time=float(time),
                centerCameraM=p.round(7).tolist(),fitPxRmse=round(float(error),2)))
            photo=cv2.imread(str(camera_dir/'images'/f't{time}.jpg'))
            for xy in projected:
                cv2.circle(photo,tuple(np.round(xy).astype(int)),4,(35,250,115),2,cv2.LINE_AA)
            for xy in [p for p in pixels if p is not None]:
                cv2.circle(photo,tuple(np.round(xy).astype(int)),4,(30,190,255),2,cv2.LINE_AA)
            cv2.imwrite(str(output/f'surface-{time}.jpg'),photo)
    estimate['cameraFrameEstimates']=[p for p in estimate['cameraFrameEstimates'] if p['kind']=='moving']+points
    estimate['method']='Camera-relative roof and face PnP against approximate carton dimensions. Sparse development fit.'
    (output/'surface-pose-fit.json').write_text(json.dumps(estimate,indent=2)+'\n')
    print(json.dumps(points,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('camera_work_dir','reconstruction','output'):
        p.add_argument(arg,type=Path)
    p.add_argument('--rectified-landmarks',type=Path)
    p.add_argument('--carton-length-m',type=float,default=.174)
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    main(a.camera_work_dir,a.reconstruction,a.output,a.rectified_landmarks,a.carton_length_m)
