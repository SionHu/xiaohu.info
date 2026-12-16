"""Exercise marker detection and metric alignment using rendered RGB views."""
import argparse
from itertools import product
import json
from pathlib import Path

import cv2
import numpy as np
from scipy.spatial.transform import Rotation

from anchor_rgb_scene import run
from anchor_known_segment import run as anchor_segment

def main(work):
    images=work/'images'
    model=work/'model'
    for path in (images,model):
        path.mkdir(exist_ok=True,parents=True)
    side=.16
    tag=cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11),7,320)
    corners=side*np.array([[-.5,.5,0],[.5,.5,0],[.5,-.5,0],[-.5,-.5,0]])
    K=np.array([[900,0,480],[0,900,360],[0,0,1.]])
    (model/'cameras.txt').write_text('1 PINHOLE 960 720 900 900 480 360\n')
    records=[]
    edge_marks={}
    for index,(x,y) in enumerate(product([-.18,-.08,.08,.18],[-.065,.065]),1):
        center=np.array([x,y,.65])
        view=Rotation.from_euler('x',180,degrees=True)
        rt=view.as_matrix()
        camera_points=(corners-center)@rt.T
        pix=(camera_points@K.T)
        pix=(pix[:,:2]/pix[:,2:]).astype(np.float32)
        matrix=cv2.getPerspectiveTransform(np.array([[0,0],[319,0],[319,319],[0,319]],np.float32),pix)
        rendered=cv2.warpPerspective(tag,matrix,(960,720),flags=cv2.INTER_NEAREST,borderValue=255)
        name=f'{index:02}.png'
        cv2.imwrite(str(images/name),rendered)
        edge_marks[name]=pix[:2].tolist()
        sfm_center=center*2.7
        q=view.as_quat(scalar_first=True)
        desc=' '.join(f'{v:.12g}' for v in [*q,*(-rt@sfm_center)])
        records.append(f'{index} {desc} 1 {name}\n\n')
    (model/'images.txt').write_text(''.join(records))
    (model/'points3D.txt').touch()
    output=work/'anchored.json'
    run(model,images,7,side,output)
    payload=json.loads(output.read_text())
    assert payload['checks']['passesAnchorSanity']
    assert abs(payload['sfmToTag']['scaleMPerUnit']-1/2.7)<.004,payload['sfmToTag']
    maximum=max(abs(cam['cameraCenterTagM'][2]-.65) for cam in payload['cameras'].values())
    assert maximum<.004,maximum
    print(f'Synthetic camera-height error ≤ {maximum*1000:.2f} mm.')
    marks=work/'edge.json'
    marks.write_text(json.dumps(edge_marks))
    segment_out=work/'segment-anchored.json'
    anchor_segment(model,marks,side,segment_out)
    result=json.loads(segment_out.read_text())
    assert result['checks']['passesAnchorSanity']
    assert abs(result['scaleMPerSfmUnit']-1/2.7)<.004

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    main(p.parse_args().work)
