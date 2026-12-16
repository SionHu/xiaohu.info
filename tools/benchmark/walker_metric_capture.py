"""Register Walker RGB and recover metric camera poses from one measured cue."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from anchor_known_segment import run as anchor_segment
from anchor_rgb_scene import run as anchor_tag
from recover_cameras import run as rgb_sfm

def checksum(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source,'sha256').hexdigest()

def main(args):
    if args.end<=args.start or args.step<=0:
        raise ValueError('Choose a positive frame interval and an end after the start.')
    calibration=json.loads(args.calibration.read_text())
    if calibration.get('checks',{}).get('passed') is False:
        raise ValueError('The supplied camera calibration failed its held-out checkerboard check.')
    args.output.mkdir(exist_ok=True,parents=True)
    if (args.output/'manifest.json').exists():
        raise ValueError('Use a new output folder to preserve the existing run.')
    times=np.arange(args.start,args.end+1e-6,args.step)
    if len(times)<6:
        raise ValueError('Sample at least six views of the stationary measured cue.')
    rgb_sfm(args.video,args.output,times,None,args.calibration,args.mask_cutoff)
    model=args.output/'camera-model'
    metric=args.output/'metric-cameras.json'
    if args.edge_pixels:
        anchor_segment(model,args.edge_pixels,args.length_m,metric)
    else:
        anchor_tag(model,args.output/'images',args.tag_id,args.length_m,metric)
    result=json.loads(metric.read_text())
    checks=result['checks']
    count=len(result.get('cameras',result.get('cameraCentersM',{})))
    manifest=dict(
        inputVideo={'name':args.video.name,'sha256':checksum(args.video)},
        calibration={'name':args.calibration.name,'sha256':checksum(args.calibration)},
        inputKind='Calibrated monocular RGB and one measured static dimension',
        requestedFrameCount=len(times),registeredFrameCount=count,
        dimension={'kind':'stationary edge' if args.edge_pixels else 'AprilTag border',
                   'lengthM':args.length_m,**({'tagId':args.tag_id} if args.tag_id is not None else {})},
        metricAnchorSanity=checks['passesAnchorSanity'],
        readyForRobotTraining=False,
        reason='Metric camera registration still requires independently verified object geometry, object poses and robot-to-scene calibration.'
    )
    (args.output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps(manifest,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('video',type=Path)
    p.add_argument('calibration',type=Path)
    p.add_argument('output',type=Path)
    cue=p.add_mutually_exclusive_group(required=True)
    cue.add_argument('--tag-id',type=int)
    cue.add_argument('--edge-pixels',type=Path,help='JSON with ordered stationary edge endpoints by extracted frame.')
    p.add_argument('--length-m',type=float,required=True)
    p.add_argument('--start',type=float,default=0)
    p.add_argument('--end',type=float,required=True)
    p.add_argument('--step',type=float,default=.4)
    p.add_argument('--mask-cutoff',type=int,default=630)
    main(p.parse_args())
