"""Construct a clearly labeled HOT3D reference scene from annotated camera/object poses."""
import argparse
import json
from pathlib import Path

import numpy as np
import pycolmap
import trimesh
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

from evaluate_hot3d import pose,rows
from reconstruct_carton import triangulate,unit

def main(source,rectified,output):
    output.mkdir(parents=True,exist_ok=True)
    camera_spec=json.loads((rectified/'camera.json').read_text())
    camera=pycolmap.Camera(model=camera_spec['colmapModel'],width=704,height=704,params=camera_spec['params'])
    camera_raw=next(c for c in json.loads((source/'camera_models.json').read_text()) if c['label']=='camera-rgb')
    raw_transform=camera_raw['T_Device_Camera']
    body_rotation=Rotation.from_quat(raw_transform['quaternion_wxyz'],scalar_first=True)
    body_translation=np.asarray(raw_transform['translation_xyz'])
    displayed=Rotation.from_euler('z',-90,degrees=True)
    times=sorted(int(row['timestamp[ns]']) for row in rows(source/'masks/mask_good_exposure.csv') if row['stream_id']=='214-1')
    head={int(row['timestamp[ns]']):row for row in rows(source/'headset_trajectory.csv')}
    tracked={(row['object_uid'],int(row['timestamp[ns]'])):row for row in rows(source/'dynamic_objects.csv')}
    metadata=json.loads((source/'metadata.json').read_text())
    ids=dict(zip(metadata['object_names'],zip(metadata['object_uids'],metadata['object_bop_uids'])))
    catalog=json.loads((source/'models_info.json').read_text())
    annotations=json.loads((rectified/'landmarks-rectified.json').read_text())
    def stamp(t):
        return times[int(np.floor(float(t)*30+.5))]
    def camera_pose(t):
        r,tr=pose(head[stamp(t)])
        orientation=(r*body_rotation*displayed).inv().as_matrix()
        return orientation,-orientation@(r.apply(body_translation)+tr)
    corner={}
    for name,observations in annotations['table'].items():
        corner[name]=triangulate([(point,camera_pose(t),camera) for t,point in observations.items() if float(t)>=10])
    back_left,back_right,front_right=[corner[v] for v in ('back_left','back_right','front_right')]
    vertical=np.array([0.,0,1.])
    edge=(back_left-back_right)*[1,1,0]
    left=unit(edge)
    forward=unit(np.cross(left,vertical))
    width=float(np.linalg.norm(edge))
    length=float(np.dot(back_right-front_right,forward))
    if length<=0:
        raise ValueError('Inconsistent reference tabletop corner orientation.')
    basis=np.array([forward,left,vertical])
    old_center=(back_left+back_right)/2-forward*length/2
    tabletop_height=.76
    center=np.array([.39,0,tabletop_height])
    def world(point):
        return basis@(point-old_center)+center
    def mesh_dims(name):
        model=catalog[ids[name][1]]
        extents=np.array([model[f'size_{axis}'] for axis in 'xyz'])
        min_corner=np.array([model[f'min_{axis}'] for axis in 'xyz'])
        return min_corner+extents/2,extents
    canon=Rotation.from_euler('x',90,degrees=True)
    def object_state(name,seconds):
        row=tracked.get((ids[name][0],stamp(seconds)))
        if row is None:
            raise LookupError(name)
        r,p=pose(row)
        c,dim=mesh_dims(name)
        center_world=world(r.apply(c)+p)
        mat=Rotation.from_matrix(basis)*r*canon.inv()
        size=dim[[0,2,1]]
        extent=np.sum(np.abs(mat.as_matrix()[2])*size/2)
        return center_world,mat,size,center_world[2]-extent
    initial_t=6.75
    final_t=16.50
    initial,initial_rotation,size,stool_height=object_state('carton_milk',initial_t)
    goal,goal_rotation,_,_=object_state('carton_milk',final_t)
    # Fit the stool outline from RGB; use the tracked resting carton underside as its plane height.
    def unproject_on_z(t,p,z):
        r,q=camera_pose(t)
        origin=-r.T@q
        ray=r.T@np.r_[camera.cam_from_img(np.asarray(p,dtype=float)),1.]
        base=(basis.T@(np.array([.39,0,z])-center)+old_center)[2]
        return world(origin+ray*((base-origin[2])/ray[2]))
    def circle(params):
        x,y,r=params
        return np.array([np.linalg.norm(unproject_on_z(t,p,stool_height)[:2]-[x,y])-r
            for t,ps in annotations['stool'].items() for p in ps])
    rim=least_squares(circle,[initial[0],initial[1],.14],
       bounds=([-2,-2,.06],[2,2,.32]),loss='soft_l1',f_scale=.01)
    stool_x,stool_y,stool_radius=rim.x
    goal_direction=goal_rotation.as_matrix()[:,2]
    tabletop_height=float(np.median([object_state(name,final_t)[3] for name in
                    ['carton_milk','carton_oj','puzzle_toy']]))
    ctx=[]
    for obj in ('carton_oj','puzzle_toy','holder_gray','mug_patterned','spoon_wooden'):
        at=initial_t
        try:
            p,r,s,bottom=object_state(obj,at)
        except LookupError:
            continue
        # Width/height in each object's canonical frame, with ground-truth center and orientation.
        artifact=f'context-{ids[obj][1]}.json'
        original=source/f"obj_{int(ids[obj][1]):06d}.glb"
        if original.is_file():
            mesh=trimesh.load(original,force='scene').to_geometry()
            model_center,_=mesh_dims(obj)
            pts=canon.apply(mesh.vertices-model_center)
            (output/artifact).write_text(json.dumps(dict(vertices=pts.round(6).reshape(-1).tolist(),
                faces=mesh.faces.reshape(-1).tolist(),
                colors=np.asarray(mesh.visual.vertex_colors)[:,:3].reshape(-1).tolist()),
                separators=(',',':'))+'\n')
        ctx.append(dict(name=obj,center=p.tolist(),size=s.tolist(),quaternion=r.as_quat(scalar_first=True).tolist(),
                        mesh=artifact if original.is_file() else None,color={'carton_oj':'#ee9d3f','puzzle_toy':'#2d9f67','holder_gray':'#b58356',
                               'mug_patterned':'#e8dabb','spoon_wooden':'#cc9b52'}[obj]))
    half_extent=np.array([length,width])/2
    lower=np.array([.39,0])-half_extent
    upper=np.array([.39,0])+half_extent
    for item in ctx:
        p=np.asarray(item['center'])
        if abs(p[2]-item['size'][2]/2-tabletop_height)>.055:
            continue
        orientation=Rotation.from_quat(item['quaternion'],scalar_first=True).as_matrix()
        margin=np.abs(orientation[:2])@(np.asarray(item['size'])/2)+.02
        lower=np.minimum(lower,p[:2]-margin)
        upper=np.maximum(upper,p[:2]+margin)
    support_center=(lower+upper)/2
    support_size=upper-lower
    trajectory=[]
    for frame in range(0,28*30):
        ts=frame/30
        objects={}
        for name in ids:
            try:
                c,r,_,_=object_state(name,ts)
            except LookupError:
                continue
            objects[name]=[*(c.round(6)),*(r.as_quat(scalar_first=True).round(6))]
        trajectory.append(dict(time=round(ts,5),objects=objects))
    carton=dict(size=size.tolist(),color='#db3d4e',initial=[*initial,0],goal=[*goal,90],
                initialRotation=initial_rotation.as_quat(scalar_first=True).tolist(),
                goalRotation=goal_rotation.as_quat(scalar_first=True).tolist(),
                placementYawDeg=float(np.degrees(np.arctan2(goal_direction[1],goal_direction[0]))))
    specification=dict(source='P0010_41c4c626',mode='HOT3D reference-assisted',armBase=[-.10,-.355,.49],liftM=.44,transitWaypoint=[.13,-.30,.98],
              supports=[dict(center=[*support_center,tabletop_height-.015],size=[*support_size,.03]),
                        dict(center=[stool_x,stool_y,stool_height-.015],radius=stool_radius,height=.03)],
              background=ctx,carton=carton,placementCompensation=[0,0,0],transferYawCompensationDeg=0)
    if (source/'milk.glb').exists():
        gltf=trimesh.load(source/'milk.glb',force='scene').to_geometry()
        origin,_=mesh_dims('carton_milk')
        vertices=canon.apply(gltf.vertices-origin)
        hull=trimesh.Trimesh(vertices=vertices,faces=gltf.faces).convex_hull
        # Embed a small convex collision mesh while preserving all measured vertices for render.
        specification['carton']['collisionMesh']=dict(vertices=hull.vertices.round(7).tolist(),faces=hull.faces.tolist())
        colors=gltf.visual.vertex_colors
        (output/'carton-mesh.json').write_text(json.dumps(dict(
            vertices=vertices.round(6).reshape(-1).tolist(),faces=gltf.faces.reshape(-1).tolist(),
            colors=np.asarray(colors)[:,:3].reshape(-1).tolist()),separators=(',',':'))+'\n')
    report=dict(tableWidthM=round(width,4),tableDepthM=round(length,4),collisionSupportSizeM=support_size.round(4).tolist(),tableHeightM=round(tabletop_height,4),stoolHeightM=round(float(stool_height),4),
         stoolRimFitMm=round(float(np.sqrt(np.mean(rim.fun**2))*1000),1),
         pickup=dict(time=initial_t,centerM=initial.round(5).tolist()),
         placement=dict(time=final_t,centerM=goal.round(5).tolist()),
         source='HOT3D camera poses, nominal intrinsics, object tracks and mesh bounding boxes',
         table='Support surfaces reconstructed from RGB landmark observations and reference camera poses. The stool height uses the measured resting carton underside. The tabletop collision footprint includes the tracked footprints of resting tabletop props. Table origin is arbitrary.',
         trackedFrames=len(trajectory))
    (output/'world-alignment.json').write_text(json.dumps(dict(axes=basis.tolist(),anchorWorld=old_center.tolist(),anchorScene=center.tolist()))+'\n')
    (output/'reference-scene.json').write_text(json.dumps(specification,indent=2)+'\n')
    (output/'reference-report.json').write_text(json.dumps(report,indent=2)+'\n')
    (output/'reference-motion.json').write_text(json.dumps(trajectory,separators=(',',':'))+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for value in ('hot3d_reference_files','rectified_rgb_work','output'):
        p.add_argument(value,type=Path)
    a=p.parse_args()
    main(a.hot3d_reference_files,a.rectified_rgb_work,a.output)
