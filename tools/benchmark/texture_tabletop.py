"""Fuse visible tabletop color across RGB views in the estimated table frame."""
import argparse
import json
from pathlib import Path
import warnings

import cv2
import numpy as np
import pycolmap

def main(images, cameras, geometry, output, output_height=420):
    config=json.loads(cameras.read_text())
    scene=json.loads(geometry.read_text())
    support=scene['supports'][0]
    tx,ty,tz=support['center']
    length,width,thickness=support['size']
    output_width=round(output_height*length/width)
    xs=np.linspace(tx-length/2,tx+length/2,output_width)
    ys=np.linspace(ty+width/2,ty-width/2,output_height)
    X,Y=np.meshgrid(xs,ys)
    points=np.c_[X.reshape(-1),Y.reshape(-1),np.full(X.size,tz+thickness/2)]
    model=pycolmap.Camera(model='OPENCV_FISHEYE',width=704,height=704,params=config['params'])
    collection=[]
    for ts in ['10.00','11.00','12.00','13.00','14.50','15.50','16.25','16.50','16.75','17.00']:
        config_at_time=config['poses'].get(ts)
        frame=cv2.imread(str(images/f't{ts}.jpg'))
        if config_at_time is None or frame is None:
            continue
        camera=points@np.asarray(config_at_time['R']).T+np.asarray(config_at_time['t'])
        pixels=model.img_from_cam(camera,False).reshape((*X.shape,2)).astype('float32')
        bgr=cv2.remap(frame,pixels,None,cv2.INTER_LINEAR)
        lab=cv2.cvtColor(bgr,cv2.COLOR_BGR2LAB)
        L,a,b=np.moveaxis(lab,-1,0)
        # Ignore frame boundaries, highlights, dark background and contrasting props.
        usable=(L>88)&(L<235)&(a>124)&(a<163)&(b>137)&(b<194)
        usable&=(camera[:,2].reshape(X.shape)>0)
        collection.append(np.where(usable[:,:,None],bgr,np.nan))
    if not collection:
        raise ValueError('No contributing frame is present.')
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        median=np.nanmedian(collection,axis=0)
    coverage=np.sum(np.isfinite(np.asarray(collection)[...,0]),axis=0)
    holes=(coverage<2)
    result=np.nan_to_num(median).astype('uint8')
    repaired=cv2.inpaint(result,holes.astype('uint8')*255,4,cv2.INPAINT_TELEA)
    output.mkdir(parents=True,exist_ok=True)
    cv2.imwrite(str(output/'table-albedo.jpg'),repaired,[cv2.IMWRITE_JPEG_QUALITY,94])
    cv2.imwrite(str(output/'table-coverage.png'),np.minimum(coverage,10).astype('uint8')*25)
    metrics=dict(contributingViews=len(collection),pixelsSeenInAtLeastTwoViewsPct=round(100*np.mean(~holes),1),
                 notes='Warm-color filtering and the temporal median reject some foreground pixels. Occluded or weakly observed texels were inpainted.')
    (output/'table-appearance.json').write_text(json.dumps(metrics,indent=2)+'\n')
    print(json.dumps(metrics,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for path in ('frames','rgb_cameras','scene','output'):
        p.add_argument(path,type=Path)
    a=p.parse_args()
    main(a.frames,a.rgb_cameras,a.scene,a.output)
