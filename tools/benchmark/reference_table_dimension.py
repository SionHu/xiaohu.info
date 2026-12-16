"""Estimate a tabletop reference dimension for a calibration-aided comparison.

This evaluator uses reference camera poses and RGB-marked corners. Its output
represents a measured reference in a controlled ablation. Never pass it into
the strict RGB-only benchmark.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pycolmap
from scipy.spatial.transform import Rotation

from evaluate_hot3d import pose,rows
from reconstruct_carton import triangulate

def measure(annotations,camera_path,reference,output):
    marks=json.loads(annotations.read_text())['table']
    metadata=json.loads(camera_path.read_text())
    camera=pycolmap.Camera(model=metadata['colmapModel'],width=704,height=704,params=metadata['params'])
    calibrated=next(x for x in json.loads((reference/'camera_models.json').read_text()) if x['label']=='camera-rgb')
    raw=calibrated['T_Device_Camera']
    device_rotation=Rotation.from_quat(raw['quaternion_wxyz'],scalar_first=True)
    device_origin=np.array(raw['translation_xyz'])
    view=Rotation.from_euler('z',-90,degrees=True)
    frames=sorted(int(row['timestamp[ns]']) for row in rows(reference/'masks/mask_good_exposure.csv') if row['stream_id']=='214-1')
    heads={int(row['timestamp[ns]']):row for row in rows(reference/'headset_trajectory.csv')}
    def ray(t,p):
        time=frames[int(np.floor(float(t)*30+.5))]
        r,t=pose(heads[time])
        cam_r=(r*device_rotation*view).inv().as_matrix()
        cam_t=-cam_r@(r.apply(device_origin)+t)
        return p,(cam_r,cam_t),camera
    groups=[[ray(t,p) for t,p in marks[group].items() if float(t)>=10]
            for group in ('back_left','back_right')]
    ends=np.array([triangulate(group) for group in groups])
    errors=[]
    for group in groups:
        for i,target in enumerate(group):
            location=triangulate(group[:i]+group[i+1:])
            observed,(r,t),cam=target
            predicted=cam.img_from_cam(r@location+t)
            errors.append(np.linalg.norm(predicted-observed))
    distance=float(np.linalg.norm(ends[0]-ends[1]))
    report=dict(tableWidthM=round(distance,5),heldOutCornerMedianPx=round(float(np.median(errors)),2),
        heldOutCornerMaxPx=round(float(np.max(errors)),2),
        provenance='RGB-marked tabletop ends triangulated with HOT3D reference camera poses. Only this scalar dimension may enter the calibration-aided ablation.')
    output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for label in ('rectified_landmarks','rectified_camera','evaluation_directory','output'):
        p.add_argument(label,type=Path)
    a=p.parse_args()
    measure(a.rectified_landmarks,a.rectified_camera,a.evaluation_directory,a.output)
