"""Score frozen RGB estimates against HOT3D annotations in a separate process."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

def rows(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))

def pose(row):
    return (Rotation.from_quat([float(row['q_wo_'+axis]) for axis in 'wxyz'],scalar_first=True),
            np.array([float(row[f't_wo_{axis}[m]']) for axis in 'xyz']))

def main(frozen, evaluation, output):
    data=json.loads(frozen.read_text())
    model=json.loads((evaluation/'models_info.json').read_text())['17']
    center=np.array([model[f'min_{axis}']+.5*model[f'size_{axis}'] for axis in 'xyz'])
    calibration=next(c for c in json.loads((evaluation/'camera_models.json').read_text()) if c['label']=='camera-rgb')
    extrinsic=calibration['T_Device_Camera']
    camera_to_device=Rotation.from_quat(extrinsic['quaternion_wxyz'],scalar_first=True)
    camera_offset=np.array(extrinsic['translation_xyz'])
    timestamps=sorted(int(r['timestamp[ns]']) for r in rows(evaluation/'masks/mask_good_exposure.csv') if r['stream_id']=='214-1')
    device={int(row['timestamp[ns]']):row for row in rows(evaluation/'headset_trajectory.csv')}
    poses={int(row['timestamp[ns]']):row for row in rows(evaluation/'dynamic_objects.csv') if row['object_uid']==model['original_id']}
    view_rotation=Rotation.from_euler('z',90,degrees=True)
    result=[]
    for est in data['cameraFrameEstimates']:
        frame=int(np.floor(30*est['time']+.5))
        stamp=timestamps[frame]
        if stamp not in device or stamp not in poses:
            continue
        object_to_world,object_origin=pose(poses[stamp])
        device_to_world,device_center=pose(device[stamp])
        object_center=object_to_world.apply(center)+object_origin
        reference=view_rotation.apply(camera_to_device.inv().apply(device_to_world.inv().apply(object_center-device_center)-camera_offset))
        diff=(np.array(est['centerCameraM'])-reference)*1000
        result.append(dict(time=est['time'],kind=est['kind'],frame=frame,centerErrorMm=round(float(np.linalg.norm(diff)),1),
                           cameraAxisErrorMm=np.round(diff,1).tolist()))
    groups={}
    for kind in ('pickup','moving','placement'):
        values=[r['centerErrorMm'] for r in result if r['kind']==kind]
        if values:
            groups[kind]=dict(samples=len(values),medianErrorMm=round(float(np.median(values)),1),
                              maxErrorMm=round(float(np.max(values)),1))
    report=dict(source='P0010_41c4c626',annotationUse='Evaluation only, after the RGB result was frozen',
                timing='Native RGB index matched to the 30 fps preview; 90 degree clockwise display rotation checked against published RGB boxes. Used nominal headset-to-camera extrinsic.',
                frozenFitSha256=hashlib.sha256(frozen.read_bytes()).hexdigest(),groups=groups,frames=result)
    output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(groups,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('frozen_rgb_fit','isolated_hot3d_annotations','report'):
        p.add_argument(name,type=Path)
    args=p.parse_args()
    main(args.frozen_rgb_fit,args.isolated_hot3d_annotations,args.report)
