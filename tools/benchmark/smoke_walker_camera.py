"""Check the camera-calibration fit on held-out synthetic RGB corner views."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from scipy.spatial.transform import Rotation

from calibrate_walker_camera import calibrate

def test(output):
    pattern=(9,6)
    world=np.zeros((np.prod(pattern),3),np.float32)
    world[:,:2]=np.mgrid[:pattern[0],:pattern[1]].T.reshape(-1,2)
    world[:,:2]-=(np.asarray(pattern)-1)/2
    K=np.array([[560.,0,350.],[0,552.,354.],[0,0,1.]])
    D=np.array([-.052,.019,.001,-.0008,0])
    rng=np.random.default_rng(5)
    views=[]
    for index in range(30):
        orientation=Rotation.from_euler('xyz',rng.uniform(-22,22,3),degrees=True).as_rotvec()
        position=np.r_[rng.uniform([-2.5,-3.6],[2.5,3.6]),rng.uniform(10.5,15)]
        pixels=cv2.projectPoints(world,orientation,position,K,D)[0].reshape(-1,2)
        pixels+=rng.normal(0,.08,pixels.shape)
        views.append((index*.6,pixels))
    report=calibrate(views,pattern,False)
    assert report['checks']['passed'],report['checks']
    assert np.max(np.abs(np.array(report['params'][:4])-[560,552,350,354]))<2.5, report['params']
    output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report['checks'],indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('report',type=Path)
    test(p.parse_args().report)
