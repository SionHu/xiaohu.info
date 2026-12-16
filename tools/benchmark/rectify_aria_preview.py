"""Rectify a displayed Aria RGB preview using nominal intrinsics only."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from projectaria_tools.core import calibration
from projectaria_tools.core.sophus import SE3

from fit_carton_surfaces import FACE,ROOF

SIZE=704

def process(camera_metadata, input_frames, landmarks, output, focal):
    cameras=json.loads(camera_metadata.read_text())
    spec=next(camera for camera in cameras if camera['label']=='camera-rgb')
    params=np.array(spec['projectionParams'],dtype=float)
    if spec['imageWidth']!=spec['imageHeight']:
        raise ValueError('This preview helper expects square native RGB.')
    scale=SIZE/spec['imageWidth']
    params[0]*=scale
    params[1:3]=(params[1:3]+.5)*scale-.5
    # Use only the intrinsics. Identity is intentional in both calibration objects.
    original=calibration.CameraCalibration('rgb',calibration.CameraModelType.FISHEYE624,
                                           params,SE3(),SIZE,SIZE,None,1.35,'')
    rectified=calibration.get_linear_camera_calibration(SIZE,SIZE,focal)
    output.mkdir(parents=True,exist_ok=True)
    frames=output/'input'
    frames.mkdir(exist_ok=True)
    for filename in sorted(input_frames.glob('t*.jpg')):
        image=cv2.imread(str(filename))
        if image.shape[:2]!=(SIZE,SIZE):
            raise ValueError(f'Expected a {SIZE} px frame: {filename}')
        raw=cv2.rotate(image,cv2.ROTATE_90_COUNTERCLOCKWISE)
        corrected=calibration.distort_by_calibration(raw,rectified,original)
        cv2.imwrite(str(frames/filename.name),cv2.rotate(corrected,cv2.ROTATE_90_CLOCKWISE),
                    [cv2.IMWRITE_JPEG_QUALITY,96])
    def transform(pt):
        native=np.array([pt[1],SIZE-1-pt[0]])
        pixel=rectified.project_no_checks(original.unproject_no_checks(native))
        return [round(SIZE-1-float(pixel[1]),3),round(float(pixel[0]),3)]
    marker=json.loads(landmarks.read_text())
    for group in ('table','pickup_top_center','placed_front_center'):
        if group=='table':
            marker[group]={name:{t:transform(p) for t,p in values.items()} for name,values in marker[group].items()}
        else:
            marker[group]={t:transform(p) for t,p in marker[group].items()}
    for group in ('stool','front_face','placed_orientation','scale_segment'):
        marker[group]={t:[transform(p) for p in points] for t,points in marker[group].items()}
    marker['surfaceRoof']={time:[None if p is None else transform(p) for p in points] for time,points in ROOF.items()}
    marker['surfaceFace']={time:[transform(p) for p in points] for time,points in FACE.items()}
    (output/'landmarks-rectified.json').write_text(json.dumps(marker,indent=2)+'\n')
    params=rectified.get_projection_params()
    calibrated=dict(imageSize=[SIZE,SIZE],colmapModel='PINHOLE',
                    params=[float(params[0]),float(params[1]),SIZE-1-float(params[3]),float(params[2])])
    (output/'camera.json').write_text(json.dumps(calibrated,indent=2)+'\n')
    print(f'Rectified {len(list(frames.glob("*.jpg")))} RGB frames.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for label in ('camera_models_json','input_frames','landmarks','output'):
        p.add_argument(label,type=Path)
    p.add_argument('--focal',type=float,default=315)
    a=p.parse_args()
    process(a.camera_models_json,a.input_frames,a.landmarks,a.output,a.focal)
