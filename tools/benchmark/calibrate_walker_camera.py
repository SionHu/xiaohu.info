"""Estimate Walker RGB intrinsics from video of a stationary checkerboard."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

SIZE=(704,704)

def read_views(source, step, pattern):
    capture=cv2.VideoCapture(str(source))
    fps=capture.get(cv2.CAP_PROP_FPS)
    if fps<=0:
        raise ValueError('Could not open the RGB checkerboard video.')
    step_frames=max(1,round(step*fps))
    index=0
    views=[]
    while capture.grab():
        if index%step_frames==0:
            ok,frame=capture.retrieve()
            if ok:
                small=cv2.resize(frame,SIZE,interpolation=cv2.INTER_AREA)
                gray=cv2.cvtColor(small,cv2.COLOR_BGR2GRAY)
                ok,pixels=cv2.findChessboardCornersSB(gray,pattern,
                    cv2.CALIB_CB_NORMALIZE_IMAGE|cv2.CALIB_CB_EXHAUSTIVE|cv2.CALIB_CB_ACCURACY)
                if ok:
                    views.append((index/fps,pixels.reshape(-1,2)))
        index+=1
    capture.release()
    return views

def calibrate(views, pattern, fisheye):
    nx,ny=pattern
    world=np.zeros((nx*ny,3),dtype=np.float32)
    world[:,:2]=np.mgrid[:nx,:ny].T.reshape(-1,2)
    train=[p for i,(_,p) in enumerate(views) if i%5!=2]
    heldout=[(t,p) for i,(t,p) in enumerate(views) if i%5==2]
    if len(train)<10 or len(heldout)<3:
        raise ValueError('Need at least 13 detected views, including tilted views across the frame.')
    if fisheye:
        flags=cv2.fisheye.CALIB_RECOMPUTE_EXTRINSIC|cv2.fisheye.CALIB_CHECK_COND|cv2.fisheye.CALIB_FIX_SKEW
        score,K,D,_,_=cv2.fisheye.calibrate(
            [world.reshape(-1,1,3) for _ in train],[p.reshape(-1,1,2) for p in train],
            SIZE,np.zeros((3,3)),np.zeros((4,1)),flags=flags)
        params=[K[0,0],K[1,1],K[0,2],K[1,2],*D.ravel()]
        model='OPENCV_FISHEYE'
    else:
        score,K,D,_,_=cv2.calibrateCamera([world for _ in train],
            [p.reshape(-1,1,2) for p in train],SIZE,None,None,flags=cv2.CALIB_FIX_K3)
        params=[K[0,0],K[1,1],K[0,2],K[1,2],*D.ravel()[:4]]
        model='OPENCV'
    use=(world[:,0].astype(int)+world[:,1].astype(int))%2==0
    checks=[]
    for t,pixels in heldout:
        if fisheye:
            norm=cv2.fisheye.undistortPoints(pixels.reshape(-1,1,2),K,D).reshape(-1,2)
            ok,r,z=cv2.solvePnP(world[use],norm[use],np.eye(3),None)
            predicted=cv2.fisheye.projectPoints(world[~use].reshape(-1,1,3),r,z,K,D)[0]
        else:
            ok,r,z=cv2.solvePnP(world[use],pixels[use],K,D)
            predicted=cv2.projectPoints(world[~use],r,z,K,D)[0]
        if ok:
            errors=np.linalg.norm(predicted.reshape(-1,2)-pixels[~use],axis=1)
            checks.append(dict(timeS=round(t,3),p95Px=round(float(np.percentile(errors,95)),3)))
    if len(checks)<3:
        raise ValueError('Fewer than three held-out views could be scored.')
    spread=np.ptp(np.vstack(train),axis=0)
    x_ok=bool(np.min(spread/np.asarray(SIZE))>=.65)
    return dict(imageSize=list(SIZE),colmapModel=model,params=[float(x) for x in params],
                checks=dict(fittedViews=len(train),heldOutViews=checks,fittedRmsPx=round(float(score),3),
                spansCenterAndEdges=x_ok,passed=x_ok and max(p['p95Px'] for p in checks)<1.5))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkerboard_video',type=Path)
    parser.add_argument('calibration_json',type=Path)
    parser.add_argument('--columns',type=int,required=True,help='Internal corner columns')
    parser.add_argument('--rows',type=int,required=True,help='Internal corner rows')
    parser.add_argument('--sample-every-s',type=float,default=.6)
    parser.add_argument('--fisheye',action='store_true')
    args=parser.parse_args()
    shape=(args.columns,args.rows)
    result=calibrate(read_views(args.checkerboard_video,args.sample_every_s,shape),shape,args.fisheye)
    args.calibration_json.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
