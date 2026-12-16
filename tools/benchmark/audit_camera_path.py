"""Diagnose RGB scene drift using only a frozen RGB camera path as prediction."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from evaluate_hot3d import pose, rows

def main(rgb, labels, output):
    fit=json.loads(rgb.read_text())
    calibration=next(c for c in json.loads((labels/'camera_models.json').read_text()) if c['label']=='camera-rgb')
    rotation=Rotation.from_quat(calibration['T_Device_Camera']['quaternion_wxyz'],scalar_first=True)
    offset=np.asarray(calibration['T_Device_Camera']['translation_xyz'])
    # Explorer rotates the native sensor view 90 degrees clockwise for display.
    native_view=Rotation.from_euler('z',-90,degrees=True)
    rgb_timestamps=sorted(int(row['timestamp[ns]']) for row in rows(labels/'masks/mask_good_exposure.csv') if row['stream_id']=='214-1')
    head={int(row['timestamp[ns]']):row for row in rows(labels/'headset_trajectory.csv')}
    reference=[]
    prediction=[]
    rotations=[]
    times=[]
    for time,value in sorted(fit['poses'].items()):
        secs=float(time)
        stamp=rgb_timestamps[int(np.floor(30*secs+.5))]
        if stamp not in head:
            continue
        up,center=pose(head[stamp])
        ref_rotation=(up*rotation*native_view).as_matrix()
        est_rotation=np.asarray(value['R']).T
        rotations.append(ref_rotation@est_rotation.T)
        reference.append(up.apply(offset)+center)
        prediction.append(-est_rotation@value['t'])
        times.append(secs)
    reference=np.array(reference)
    prediction=np.array(prediction)
    times=np.array(times)
    rotations=np.array(rotations)
    anchor=(times>=9)&(times<=12)
    rigid=Rotation.from_matrix(rotations[anchor]).mean()
    offset=np.median(reference[anchor]-rigid.apply(prediction[anchor]),axis=0)
    error=1000*np.linalg.norm(reference-(rigid.apply(prediction)+offset),axis=1)
    angle=np.degrees((rigid.inv()*Rotation.from_matrix(rotations)).magnitude())
    windows={'pickup':(6.75,7.25),'transfer':(8.,11.),'placement':(16.25,17.)}
    result={}
    for name,(start,end) in windows.items():
        mask=(times>=start)&(times<=end)
        result[name]=dict(samples=int(mask.sum()),medianCenterErrorMm=round(float(np.median(error[mask])),1),
                          medianOrientationErrorDeg=round(float(np.median(angle[mask])),2))
    report=dict(
        source='P0010_41c4c626',
        method='Evaluation-only rigid alignment on background RGB camera frames at 9–12 s. Scale is fixed to the RGB table-width prior. No ground-truth calibration was passed to the reconstruction.',
        windows=result,frameTimesS=times.tolist(),cameraCenterErrorMm=error.round(1).tolist(),
        cameraOrientationErrorDeg=angle.round(2).tolist(),
    )
    output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for path in ('rgb_cameras','evaluation_annotations','report'):
        p.add_argument(path,type=Path)
    a=p.parse_args()
    main(a.rgb_cameras,a.evaluation_annotations,a.report)
