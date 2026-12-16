"""Build additional measured HOT3D task scenes from archived object poses."""
import argparse
import json
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial.transform import Rotation

from evaluate_hot3d import pose,rows
from reconstruct_carton import unit

TASKS={
    'kitchen':dict(sequence='P0002_2ea9af5b',target='can_tomato_sauce',title='Tomato can lift and return',
                   start=0.,duration=13.,pickup=2.25,placement=8.5,waypoint=5.0),
    'desk':dict(sequence='P0015_dbe00981',target='mug_white',title='White mug transfer',
                   start=24.,duration=24.,pickup=26.5,placement=38.5,waypoint=31.0),
    'birdhouse':dict(sequence='P0011_ad5f7dee',target='holder_black',title='Black cup to stool',
                   start=7.,duration=24.,pickup=21.5,placement=30.8,waypoint=25.0),
}

def main(name,reference_root,meshes,output):
    task=TASKS[name]
    source=reference_root/task['sequence']
    info=json.loads((source/'metadata.json').read_text())
    models=json.loads((meshes/'models_info.json').read_text())
    identities=dict(zip(info['object_names'],zip(info['object_uids'],info['object_bop_uids'])))
    times=sorted(int(row['timestamp[ns]']) for row in rows(source/'masks/mask_good_exposure.csv') if row['stream_id']=='214-1')
    headset={int(row['timestamp[ns]']):row for row in rows(source/'headset_trajectory.csv')}
    dynamic={(row['object_uid'],int(row['timestamp[ns]'])):row for row in rows(source/'dynamic_objects.csv')}
    calibration=next(cam for cam in json.loads((source/'camera_models.json').read_text()) if cam['label']=='camera-rgb')
    device_r=Rotation.from_quat(calibration['T_Device_Camera']['quaternion_wxyz'],scalar_first=True)
    item=task['target']
    def ts(when):
        return times[int(np.floor(30*when+.5))]
    def bounds(object_name):
        model=models[identities[object_name][1]]
        length=np.array([model[f'size_{axis}'] for axis in 'xyz'])
        return np.array([model[f'min_{axis}'] for axis in 'xyz'])+length/2,length
    canon=Rotation.from_euler('x',90,degrees=True)
    def locate(object_name,when):
        track=dynamic[(identities[object_name][0],ts(when))]
        r,origin=pose(track)
        c,dim=bounds(object_name)
        return origin+r.apply(c),r*canon.inv(),dim[[0,2,1]]
    raw_pick,_,_=locate(item,task['pickup'])
    raw_goal,_,_=locate(item,task['placement'])
    head,_=pose(headset[ts(task['pickup'])])
    direction=(head*device_r).apply([0,0,1])*[1,1,0]
    forward=unit(direction)
    upright=np.array([0.,0.,1.])
    left=np.cross(upright,forward)
    basis=np.array([forward,left,upright])
    basis_rotation=Rotation.from_matrix(basis)
    center=(raw_pick+raw_goal)/2
    offset=np.array([.35,-.07,.65])
    output.mkdir(exist_ok=True,parents=True)
    assets={}
    for object_name,(_,model_id) in identities.items():
        mesh_path=meshes/f'obj_{int(model_id):06d}.glb'
        if not mesh_path.exists():
            raise ValueError(f'Missing reference model {mesh_path}')
        mesh=trimesh.load(mesh_path,force='scene').to_geometry()
        c,_=bounds(object_name)
        pts=canon.apply(mesh.vertices-c)
        cols=np.asarray(mesh.visual.vertex_colors)[:,:3]
        filename='carton-mesh.json' if object_name==item else f'object-{model_id}.json'
        (output/filename).write_text(json.dumps(dict(vertices=pts.round(6).reshape(-1).tolist(),
           faces=mesh.faces.reshape(-1).tolist(),colors=cols.reshape(-1).tolist()),separators=(',',':'))+'\n')
        assets[object_name]=(pts,mesh.faces,filename)
    def in_scene(object_name,when):
        p,r,s=locate(object_name,when)
        location=basis@(p-center)+offset
        orientation=basis_rotation*r
        extent=orientation.apply(assets[object_name][0])
        return location,orientation,s,float(location[2]+extent[:,2].min())
    p,pq,dims,base_z=in_scene(item,task['pickup'])
    q,qq,_,goal_z=in_scene(item,task['placement'])
    # The table/stool shape is an approximation. The support heights are anchored
    # to the recorded underside of stationary objects, not synthetic artist poses.
    context=[]
    contact_groups=[(q,goal_z,dims)]
    if abs(base_z-goal_z)<.045:
        contact_groups.append((p,base_z,dims))
    pickup_group=[]
    for obj in identities:
        if obj==item:
            continue
        try:
            c,ori,d,bottom=in_scene(obj,task['pickup'])
        except LookupError:
            continue
        points,faces,render_file=assets[obj]
        collision=trimesh.Trimesh(vertices=points,faces=faces).convex_hull
        context.append(dict(name=obj,center=c.tolist(),size=d.tolist(),
             quaternion=ori.as_quat(scalar_first=True).tolist(),mesh=render_file,color='#9d9a86',
             collisionMesh=dict(vertices=collision.vertices.round(7).tolist(),faces=collision.faces.tolist())))
        if abs(bottom-goal_z)<.055:
            contact_groups.append((c,bottom,d))
        elif abs(bottom-base_z)<.055:
            pickup_group.append((c,bottom,d))
    lows=[c[:2]-d[:2]/2 for c,_z,d in contact_groups]
    highs=[c[:2]+d[:2]/2 for c,_z,d in contact_groups]
    low=np.min(lows,axis=0)-.12
    high=np.max(highs,axis=0)+.12
    top_center=(low+high)/2
    top_extent=np.maximum(.36, high-low)
    supports=[dict(center=[*top_center,goal_z-.015],size=[*top_extent,.03])]
    if abs(base_z-goal_z)>=.045:
        c=np.mean([p[:2],*[r[:2] for r,_z,_d in pickup_group]],axis=0)
        radius=max(.15,np.linalg.norm(p[:2]-c)+.10)
        supports.append(dict(center=[*c,base_z-.015],radius=radius,height=.03))
    group_path=[]
    start=int(round(task['start']*30))
    until=min(len(times),int(round((task['start']+task['duration'])*30)))
    for i in range(start,until):
        frame={}
        for object_name in identities:
            try:
                pb,r,_,_=in_scene(object_name,i/30)
            except LookupError:
                continue
            frame[object_name]=[*(pb.round(6)),*(r.as_quat(scalar_first=True).round(6))]
        group_path.append(dict(time=round((i-start)/30,5),objects=frame))
    verts,faces,_=assets[item]
    hull=trimesh.Trimesh(vertices=verts,faces=faces).convex_hull
    yaw=float(np.degrees(np.arctan2(qq.as_matrix()[1,2],qq.as_matrix()[0,2])))
    initial=[*p,0]
    goal=[*q,0]
    reference_waypoint,_,_,_=in_scene(item,task['waypoint'])
    clearance=max(base_z,goal_z)+dims[2]/2+.17
    trial_waypoint=np.array([*reference_waypoint[:2],max(clearance,min(reference_waypoint[2],1.12))])
    scene=dict(source=task['sequence'],episode=name,objectName=item,title=task['title'],
          sourceStart=task['start'],sourceDuration=task['duration'],mode='HOT3D reference-assisted',
          stageTimes=dict(pickup=task['pickup'],placement=task['placement']),
          armBase=[.06,-.44,.53],liftM=max(.25,clearance-p[2]),transitWaypoint=trial_waypoint.tolist(),
          supports=supports,background=context,
          carton=dict(size=dims.tolist(),initial=initial,goal=goal,color='#ad553a',
             initialRotation=pq.as_quat(scalar_first=True).tolist(),goalRotation=qq.as_quat(scalar_first=True).tolist(),
             placementYawDeg=yaw,collisionMesh=dict(vertices=hull.vertices.round(7).tolist(),faces=hull.faces.tolist())))
    report=dict(source=task['sequence'],task=task['title'],target=item,
                pickupTimeS=task['pickup'],placementTimeS=task['placement'],
                pickupCenterM=p.round(5).tolist(),placementCenterM=q.round(5).tolist(),
                dimensionsM=dims.round(5).tolist(),trackedFrames=len(group_path),
                supportNote='The annotated CAD/object trajectories retain metric relative positions. Support top heights come from stationary tracked meshes. Support footprints are approximate.')
    (output/'reference-scene.json').write_text(json.dumps(scene,indent=2)+'\n')
    (output/'reference-report.json').write_text(json.dumps(report,indent=2)+'\n')
    (output/'reference-motion.json').write_text(json.dumps(group_path,separators=(',',':'))+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('scene',choices=TASKS)
    for path in ('reference_archives','bop_assets','output'):
        p.add_argument(path,type=Path)
    a=p.parse_args()
    main(a.scene,a.reference_archives,a.bop_assets,a.output)
