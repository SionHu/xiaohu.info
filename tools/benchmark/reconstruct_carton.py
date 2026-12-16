"""Fit the carton and support surfaces using an RGB-only camera reconstruction."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
import pycolmap
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

def unit(v):
    return v/np.linalg.norm(v)

def rigid(image):
    pose=image.cam_from_world()
    return pose.rotation.matrix(), np.array(pose.translation)

def triangulate(observations):
    rows=[]
    for p2d, (r,t),camera in observations:
        u,v=camera.cam_from_img(np.array(p2d,dtype=float))
        p=np.c_[r,t]
        rows.extend([p[0]-u*p[2],p[1]-v*p[2]])
    point=np.linalg.svd(rows)[2][-1]
    return point[:3]/point[3]

def main(work, annotations, output):
    track=pycolmap.Reconstruction(work/'camera-model')
    camera=next(iter(track.cameras.values()))
    camera_poses={im.name[1:-4]:rigid(im) for im in track.images.values() if im.has_pose}
    labels=json.loads(annotations.read_text())
    def obs(landmark):
        return [(xy,camera_poses[t],camera) for t,xy in landmark.items()]
    table={name:triangulate(obs({t:p for t,p in pixels.items() if float(t)>=10}))
           for name,pixels in labels['table'].items()}
    a,b,c=(table[key] for key in ['back_left','back_right','front_right'])
    y=unit(a-b)
    x=unit((b-c)-y*np.dot(b-c,y))
    z=unit(np.cross(x,y))
    guess_rot=Rotation.from_matrix(np.column_stack([x,y,z])).as_rotvec()
    width=labels['table_width_prior_m']
    marks=list(labels['table'].values())
    def rectangle(theta):
        basis=Rotation.from_rotvec(theta[3:6]).as_matrix()
        left=theta[:3]
        right=left-basis[:,1]*theta[6]
        front=right-basis[:,0]*theta[7]
        return [left,right,front],basis
    def table_errors(theta):
        points,_=rectangle(theta)
        errors=[]
        for point,group in zip(points,marks):
            for time,pixel in group.items():
                if float(time)<10:
                    continue
                r,t=camera_poses[time]
                projected=camera.img_from_cam(r@point+t)
                errors.extend([4000,4000] if projected is None else projected-pixel)
        return np.array(errors)
    initial=np.r_[a,guess_rot,np.linalg.norm(a-b),np.dot(b-c,x)]
    table_model=least_squares(table_errors,initial,loss='soft_l1',f_scale=2.5)
    (a,b,c),basis=rectangle(table_model.x)
    x=basis[:,0]
    world_axes=basis.T
    scale=width/table_model.x[6]
    length=float(table_model.x[7]*scale)
    center=(a+b)/2-x*(length/2/scale)
    origin=np.array([.39,0,labels['table_height_prior_m']])
    def in_world(p):
        return scale*world_axes@(p-center)+origin
    def to_sfm(p):
        return world_axes.T@(p-origin)/scale+center
    cams={time:(r@world_axes.T,(r@center+t)*scale-r@world_axes.T@origin)
          for time,(r,t) in camera_poses.items()}
    corner_positions=[in_world(point) for point in [a,b,c]]
    corrections={}
    for timestamp,(r,t) in cams.items():
        rows=[]
        rhs=[]
        for corner,marks_at_corner in zip(corner_positions,marks):
            if timestamp not in marks_at_corner:
                continue
            u,v=camera.cam_from_img(np.array(marks_at_corner[timestamp],dtype=float))
            row=np.array([[1,0,-u],[0,1,-v]])
            rows.extend(row)
            rhs.extend(-row@(r@corner+t))
        if len(rows)>=4:
            corrections[float(timestamp)]=np.linalg.lstsq(rows,rhs,rcond=None)[0]
    anchors=sorted(corrections)
    corrections_array=np.array([corrections[t] for t in anchors])
    cams={ts:(r,t+np.array([np.interp(float(ts),anchors,corrections_array[:,k]) for k in range(3)]))
          for ts,(r,t) in cams.items()}
    def project(time, point):
        r,t=cams[time]
        coord=r@point+t
        return camera.img_from_cam(coord,False)
    def rays(time,pixels,height):
        r,t=cams[time]
        start=-r.T@t
        uv=camera.cam_from_img(np.array(pixels,dtype=float))
        direction=r.T@np.r_[uv,1.]
        return start+direction*(height-start[2])/direction[2]
    def fit_circle(rim):
        def err(params):
            x,y,h,r=params
            return [np.linalg.norm(rays(time,p,h)[:2]-[x,y])-r
                    for time,points in rim.items() for p in points]
        return least_squares(err,[.35,-.43,.62,.15],
             bounds=([-.45,-1.1,.32,.085],[.7,.1,.68,.28]),loss='soft_l1',f_scale=.008)
    circle=fit_circle(labels['stool'])
    sx,sy,sz,rad=circle.x
    size=np.array(labels['carton_size_prior_m'])
    pick_points=np.array([rays(t,p,sz+size[2]) for t,p in labels['pickup_top_center'].items()])
    place_points=np.array([rays(t,p,origin[2]+size[1]) for t,p in labels['placed_front_center'].items()])
    pick=np.r_[np.median(pick_points,axis=0)[:2],sz+size[2]/2]
    drop=np.r_[np.median(place_points,axis=0)[:2],origin[2]+size[1]/2]
    series=[]
    output.mkdir(parents=True,exist_ok=True)
    fit=[
        [-size[0]/2,-size[1]/2,-size[2]/2], [size[0]/2,-size[1]/2,-size[2]/2],
        [size[0]/2,-size[1]/2,size[2]/2], [-size[0]/2,-size[1]/2,size[2]/2]
    ]
    xyz=np.array(fit)
    overlays={}
    for time, quad in labels['front_face'].items():
        points=np.asarray(quad,dtype=float)
        normal=np.array([camera.cam_from_img(p) for p in points])
        ok,r,t=cv2.solvePnP(xyz,normal,np.eye(3),None,flags=cv2.SOLVEPNP_IPPE)
        if not ok:
            continue
        Rmat=cv2.Rodrigues(r)[0]
        Rc,tc=cams[time]
        M=Rc.T@Rmat
        trans=Rc.T@(t.ravel()-tc)
        pixels=np.array([project(time,M@p+trans) for p in xyz])
        residual=float(np.sqrt(np.mean(np.sum((pixels-points)**2,axis=-1))))
        series.append(dict(time=float(time),center=trans.round(5).tolist(),
                           quaternionWxyz=Rotation.from_matrix(M).as_quat(scalar_first=True).round(6).tolist(),
                           fitPixelRmse=round(residual,2)))
        overlays[time]=(points,pixels)
    # Project poses inferred from other views into held-out endpoint frames.
    heldouts={}
    for mapping,height in [('pickup_top_center',sz+size[2]),('placed_front_center',origin[2]+size[1])]:
        observations=labels[mapping]
        errors=[]
        for time,target in observations.items():
            others=[rays(t,p,height) for t,p in observations.items() if t!=time]
            prediction=project(time,np.median(others,axis=0))
            errors.append(float(np.linalg.norm(prediction-target)))
            overlays[time]=(np.array([target]),np.array([prediction]))
        heldouts[mapping]=dict(perFramePx=np.round(errors,2).tolist(),medianPx=round(float(np.median(errors)),2))
    for time,(observed,predicted) in overlays.items():
        im=cv2.imread(str(work/'images'/f't{time}.jpg'))
        for pts,col in [(observed,(20,180,255)),(predicted,(65,245,130))]:
            for xy in pts:
                cv2.circle(im,tuple(np.round(xy).astype(int)),4,col,2,cv2.LINE_AA)
            if len(pts)>1:
                cv2.polylines(im,[np.round(pts).astype('int32')],True,col,2,cv2.LINE_AA)
        cv2.imwrite(str(output/f'overlay-{time}.jpg'),im,[cv2.IMWRITE_JPEG_QUALITY,86])
    time=labels['texture_frame']
    source=cv2.imread(str(work/'images'/f't{time}.jpg'))
    tex_h,tex_w=540,208
    texture=cv2.warpPerspective(source,cv2.getPerspectiveTransform(
        np.array(labels['front_face'][time],np.float32),
        np.array([[0,tex_h-1],[tex_w-1,tex_h-1],[tex_w-1,0],[0,0]],np.float32)),(tex_w,tex_h))
    cv2.imwrite(str(output/'milk-front.jpg'),texture,[cv2.IMWRITE_JPEG_QUALITY,91])
    t='16.50'
    # Sample a clean wood patch separately from the calibrated object views.
    source=cv2.imread(str(work/'images'/f't{t}.jpg'))
    wood=source[534:584,412:474]
    cv2.imwrite(str(output/'table-surface.jpg'),wood,[cv2.IMWRITE_JPEG_QUALITY,92])
    p1,p2=labels['placed_orientation'][t]
    end_direction=rays(t,p1,origin[2]+size[1])-rays(t,p2,origin[2]+size[1])
    yaw=float(np.degrees(np.arctan2(end_direction[1],end_direction[0])))
    camera_frame_estimates=[]
    for group,center_point in [('pickup',pick),('placement',drop)]:
        times=labels['pickup_top_center'] if group=='pickup' else labels['placed_front_center']
        for time in times:
            r,t=cams[time]
            camera_frame_estimates.append(dict(kind=group,time=float(time),centerCameraM=(r@center_point+t).round(7).tolist()))
    for key in series:
        r,t=cams[f"{key['time']:.2f}"]
        camera_frame_estimates.append(dict(kind='moving',time=key['time'],
                                      centerCameraM=(r@key['center']+t).round(7).tolist()))
    metrics=dict(cameraFrameEstimates=camera_frame_estimates,
       input_sha1='c47f9089d9c944b45592672cb3d2455bcdab1bf4',image_size=[704,704],
       registered=track.num_reg_images(),points3d=track.num_points3D(),
       staticReprojectionPx=round(track.compute_mean_reprojection_error(),3),
       tableWidthScalePriorM=width,tableLengthM=round(length,4),
       tableCornerFitRmsePx=round(float(np.sqrt(np.mean(table_model.fun**2)*2)),2),
       stoolFitRmsMm=round(float(np.sqrt(np.mean(circle.fun**2))*1000),2),
       heldOutEndpoints=heldouts,objectKeyframes=series,placementYawDeg=round(yaw,2),
       endpointSpreadMm={name:np.round(np.ptp(points[:,:2],axis=0)*1000,1).tolist()
            for name,points in [('pickup',pick_points),('placement',place_points)]},
    )
    background=[]
    for name,pixel,size3,color in [
        ('Juice carton',[548,462],[.06,.056,.145],'#f2a942'),
        ('Puzzle cube',[428,398],[.055,.055,.055],'#358765'),
    ]:
        q=rays('16.50',pixel,origin[2]+size3[2])
        q[2]=origin[2]+size3[2]/2
        background.append(dict(name=name,center=q.tolist(),size=size3,color=color))
    spec=dict(source='P0010_41c4c626',armBase=[.10,-.49,.60],
           placementCompensation=[.034,-.010,0],transferYawCompensationDeg=16,background=background,
           supports=[dict(center=[.39,0,origin[2]-.015],size=[length,width,.03]),
                     dict(center=[sx,sy,sz-.015],radius=rad,height=.03)],
           carton=dict(size=labels['carton_size_prior_m'],color='#db3d4e',
                    initial=[*pick,0],goal=[*drop,90],placementYawDeg=yaw))
    (output/'rgb-cameras.json').write_text(json.dumps({
        'params':list(camera.params),
        'poses':{ts:{'R':r.tolist(),'t':t.tolist()} for ts,(r,t) in cams.items()}
    })+'\n')
    (output/'reconstruction.json').write_text(json.dumps(metrics,indent=2)+'\n')
    (output/'scene-fit.json').write_text(json.dumps(spec,indent=2)+'\n')
    print(json.dumps(dict(metrics=metrics,scene=spec),indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('camera_work_dir',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--annotations',type=Path,default=Path(__file__).with_name('carton-landmarks.json'))
    args=parser.parse_args()
    main(args.camera_work_dir,args.annotations,args.output)
