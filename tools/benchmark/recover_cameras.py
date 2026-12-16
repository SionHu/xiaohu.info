"""Recover camera poses from selected RGB frames with masked fisheye SfM."""
import argparse
from pathlib import Path
import sys
import shutil

import cv2
import numpy as np
import pycolmap as colmap

def run(source, directory, starts, focal, calibration=None, mask_cutoff=371):
    images=directory/'images'
    masks=directory/'masks'
    models=directory/'models'
    for path in (images,masks,models):
        path.mkdir(parents=True,exist_ok=True)
    yy,xx=np.ogrid[:704,:704]
    mask=(((xx-352)**2+(yy-352)**2<320**2)&(yy<mask_cutoff)).astype('uint8')*255
    if source.is_dir():
        for frame in sorted(source.glob('t*.jpg')):
            shutil.copyfile(frame,images/frame.name)
            cv2.imwrite(str(masks/(frame.name+'.png')),mask)
    else:
        capture=cv2.VideoCapture(str(source))
        for t in starts:
            capture.set(cv2.CAP_PROP_POS_MSEC,t*1000)
            ok, frame=capture.read()
            if not ok:
                raise RuntimeError(f'Could not decode {t:.2f} s from {source}')
            name=f't{t:.2f}.jpg'
            cv2.imwrite(str(images/name),cv2.resize(frame,(704,704)),[cv2.IMWRITE_JPEG_QUALITY,96])
            cv2.imwrite(str(masks/(name+'.png')),mask)
        capture.release()
    db=directory/'rgb-features.db'
    if db.exists():
        sys.exit(f'Cache already exists at {db}. Select a clean directory for a new run.')
    if calibration:
        import json
        spec=json.loads(calibration.read_text())
        if spec['imageSize']!=[704,704]:
            raise ValueError('Calibrate using the same 704 × 704 resize as the reconstruction.')
        camera_model=spec['colmapModel']
        camera_params=','.join(str(x) for x in spec['params'])
    else:
        camera_model='OPENCV_FISHEYE'
        camera_params=f'{focal},{focal},352,352,0,0,0,0'
    reader=colmap.ImageReaderOptions(camera_model=camera_model,camera_params=camera_params,mask_path=masks)
    extraction=colmap.FeatureExtractionOptions()
    extraction.num_threads=4
    colmap.extract_features(db,images,camera_mode=colmap.CameraMode.SINGLE,
                      reader_options=reader,extraction_options=extraction,device=colmap.Device.cpu)
    matching=colmap.FeatureMatchingOptions()
    matching.num_threads=4
    colmap.match_exhaustive(db,matching_options=matching,device=colmap.Device.cpu)
    options=colmap.IncrementalPipelineOptions()
    options.num_threads=4
    options.ba_refine_extra_params=False
    options.ba_refine_focal_length=False
    results=colmap.incremental_mapping(db,images,models,options=options)
    reconstruction=max(results.values(),key=lambda candidate:candidate.num_reg_images())
    destination=directory/'camera-model'
    destination.mkdir(exist_ok=True)
    reconstruction.write_text(destination)
    print(reconstruction.summary())

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    p.add_argument('work_dir',type=Path)
    p.add_argument('--start',type=float,default=5.0)
    p.add_argument('--end',type=float,default=17.0)
    p.add_argument('--step',type=float,default=.25)
    p.add_argument('--focal',type=float,default=265.0)
    p.add_argument('--calibration',type=Path,help='Optional independently calibrated 704 × 704 COLMAP intrinsics.')
    p.add_argument('--mask-cutoff',type=int,default=371,help='Mask RGB rows below this height during feature extraction.')
    args=p.parse_args()
    run(args.input,args.work_dir,np.arange(args.start,args.end+1e-5,args.step),args.focal,args.calibration,args.mask_cutoff)
