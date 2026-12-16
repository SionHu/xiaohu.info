"""Fit stationary carton endpoints jointly over their RGB-visible corners."""
import argparse
import json
from pathlib import Path

import numpy as np
import pycolmap
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

from fit_carton_surfaces import FACE, ROOF

def main(camera_file, estimate_file, scene_file, output_dir):
    config=json.loads(camera_file.read_text())
    rgb=json.loads(estimate_file.read_text())
    scene=json.loads(scene_file.read_text())
    camera=pycolmap.Camera(model='OPENCV_FISHEYE',width=704,height=704,params=config['params'])
    poses={ts:(np.asarray(p['R']),np.asarray(p['t'])) for ts,p in config['poses'].items()}
    x,y,z=np.asarray(scene['carton']['size'])/2
    roof=np.array([[-x,-y,z-.023],[0,-y,z],[x,-y,z-.023],
                   [-x,y,z-.023],[0,y,z],[x,y,z-.023]])
    front=np.array([[-x,-y,-z],[x,-y,-z],[x,-y,z-.014],[-x,-y,z-.014]])
    def orientation(kind,yaw):
        if kind=='pickup':
            return Rotation.from_euler('z',yaw).as_matrix()
        vertical_face=np.array([0,0,-1])
        long_axis=np.array([np.cos(yaw),np.sin(yaw),0])
        return np.column_stack([np.cross(vertical_face,long_axis),vertical_face,long_axis])
    def projection(positions,kind,ts,template,correction):
        center=positions[:3]
        bearing=orientation(kind,positions[3])
        rot,trans=poses[ts]
        world=template@bearing.T+center+correction
        return camera.img_from_cam(world@rot.T+trans,False)
    points=[]
    geometries={}
    for kind,pixels,template in [('pickup',ROOF,roof),('placement',FACE,front)]:
        times=list(pixels)
        initial=np.r_[scene['carton']['initial' if kind=='pickup' else 'goal'][:3],
                      0 if kind=='pickup' else np.radians(scene['carton']['placementYawDeg'])]
        def error(params):
            out=[]
            for i,(ts,labels) in enumerate(pixels.items()):
                visible=np.array([p is not None for p in labels])
                correction=params[4+3*i:7+3*i]
                predicted=projection(params[:4],kind,ts,template[visible],correction)
                out.extend((predicted-np.array([p for p in labels if p is not None])).ravel())
                # Small per-view discrepancies may be absorbed by the RGB camera model.
                out.extend(correction/.012)
            out.extend((params[:3]-initial[:3])/.18)
            return np.array(out)
        solutions=[]
        for yaw in (initial[3],initial[3]+np.pi/2,initial[3]+np.pi,initial[3]+3*np.pi/2):
            start=np.r_[initial[:3],yaw,np.zeros(3*len(times))]
            solutions.append(least_squares(error,start,loss='soft_l1',f_scale=2.5,max_nfev=650))
        best=min(solutions,key=lambda result:result.cost)
        estimates=[]
        for i,ts in enumerate(times):
            rot,trans=poses[ts]
            correction=best.x[4+3*i:7+3*i]
            camera_point=rot@(best.x[:3]+correction)+trans
            points.append(dict(kind=kind,time=float(ts),centerCameraM=camera_point.round(7).tolist()))
            estimates.append(correction.round(5).tolist())
        geometries[kind]=dict(centerWorldM=best.x[:3].round(6).tolist(),
                              yawDeg=round(float(np.degrees(best.x[3])%360),2),
                              viewCorrectionsM=estimates,
                              robustCost=round(float(best.cost),2))
    rgb['cameraFrameEstimates']=[x for x in rgb['cameraFrameEstimates'] if x['kind']=='moving']+points
    rgb['bundleEndpointFit']=geometries
    rgb['method']='RGB geometric endpoints fitted across views with known carton dimensions as priors'
    output_dir.mkdir(exist_ok=True,parents=True)
    (output_dir/'bundle-fit.json').write_text(json.dumps(rgb,indent=2)+'\n')
    print(json.dumps(geometries,indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for label in ['rgb_camera_json','frozen_rgb_fit','scene_fit','output']:
        parser.add_argument(label,type=Path)
    args=parser.parse_args()
    main(args.rgb_camera_json,args.frozen_rgb_fit,args.scene_fit,args.output)
