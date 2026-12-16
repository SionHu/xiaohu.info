"""Plan and score a contact-driven iiwa carton transfer in MuJoCo."""
import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import mujoco
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

TOOLS=Path(__file__).resolve().parent
SITE=TOOLS.parents[1]/'projects/rgb-to-humanoid/sim'
FPS=50

def vector(values):
    return ' '.join(f'{x:.8g}' for x in values)

def geom(parent, **kwargs):
    return ET.SubElement(parent,'geom',{key:str(value) for key,value in kwargs.items()})

def specifications():
    return dict(
        source='P0010_41c4c626',
        supports=[dict(center=[.39,0,.745],size=[.48,.64,.03]),
                  dict(center=[.33,-.44,.615],radius=.15,height=.03)],
        carton=dict(size=[.067,.070,.174],color='#db3d4e',
                    initial=[.33,-.42,.717,0],goal=[.35,.04,.800,90]),
    )

def build(arm_file, spec):
    root=ET.parse(arm_file).getroot()
    root.set('model','iiwa_carton_benchmark')
    asset=root.find('asset')
    asset.clear()
    root.find('compiler').attrib.pop('meshdir',None)
    root.find('option').attrib.update(timestep='.002',integrator='implicitfast',cone='elliptic',iterations='70')
    world=root.find('worldbody')
    base=world.find('body')
    base.set('pos',vector(spec.get('armBase',[-.16,-.25,.64])))
    visual=[]
    for body in base.iter('body'):
        body.set('gravcomp','1')
        for node in list(body):
            if node.tag=='geom' and node.get('class')=='visual':
                color={'orange':'#f57925','black':'#313941'}.get(node.get('material'),'#bcc5cc')
                visual.append([body.get('name'),'iiwa-'+node.get('mesh')+'.stl',[0,0,0],.8,color])
                body.remove(node)
            elif node.tag=='light':
                body.remove(node)
            elif node.tag=='geom':
                node.set('contype','2')
                node.set('conaffinity','1')
    end=base.find(".//body[@name='link7']")
    grip=ET.SubElement(end,'body',name='carton_gripper',pos='0 0 .072',gravcomp='1')
    geom(grip,name='gripper_palm',type='box',size='.065 .023 .015',pos='0 0 .019',mass='.24',contype='2',conaffinity='1')
    ET.SubElement(grip,'site',name='grasp',pos='0 0 .109',size='.004')
    stop=root.find('keyframe')
    if stop is not None:
        root.remove(stop)
    actuators=root.find('actuator')
    for ctrl in list(actuators):
        ctrl.attrib.update(gainprm='850',biasprm='0 -850 -65')
    for sign,label in [(-1,'negative'),(1,'positive')]:
        finger=ET.SubElement(grip,'body',name=label+'_jaw',pos=f'{sign*.028} 0 .074',gravcomp='1')
        ET.SubElement(finger,'joint',name=label+'_slide',type='slide',axis=f'{sign} 0 0',
                      range='0 .039',damping='7',armature='.004')
        geom(finger,name=label+'_pad',type='box',size='.007 .021 .034',pos='0 0 .025',
             mass='.06',friction='1.6 .045 .004',condim='6',solref='.004 1',
             contype='2',conaffinity='1')
        ET.SubElement(actuators,'position',name=label+'_grip',joint=label+'_slide',
                      kp='1800',kv='12',ctrlrange='0 .038',forcerange='-32 32')
    geom(world,name='floor',type='plane',size='0 0 .05',contype='1',conaffinity='3')
    for i,support in enumerate(spec['supports']):
        shape,size=('box',np.array(support['size'])/2) if 'size' in support else ('cylinder',[support['radius'],support['height']/2])
        geom(world,name=f'support_{i}',type=shape,pos=vector(support['center']),size=vector(size),
             friction='1 .01 .001',contype='1',conaffinity='3')
    for i, object in enumerate(spec.get('background',[])):
        geom(world,name=f'context_{i}',type='box',pos=vector(object['center']),
             size=vector(np.asarray(object['size'])/2),contype='1',conaffinity='3')
    body=ET.SubElement(world,'body',name='Milk carton',pos=vector(spec['carton']['initial'][:3]))
    ET.SubElement(body,'freejoint')
    geom(body,name='carton',type='box',size=vector(np.array(spec['carton']['size'])/2),
         mass='.22',friction='1.3 .025 .003',condim='6',solref='.005 1',contype='1',conaffinity='3')
    return ET.tostring(root,encoding='unicode'),visual

def plan_control(model, spec, grasp_transform=None):
    data=mujoco.MjData(model)
    tcp=model.site('grasp').id
    bounds=model.jnt_range[:7].T
    x0=np.array([.2,.8,-.5,-1.6,.3,1,0])
    origin=np.array(spec['carton']['initial'][:3])
    destination=np.array(spec['carton']['goal'][:3])
    yaw=np.radians(spec['carton'].get('placementYawDeg',0)+spec.get('transferYawCompensationDeg',0))
    long_axis=np.array([np.cos(yaw),np.sin(yaw),0])
    front_axis=np.array([0,0,-1.])
    object_goal_rotation=Rotation.from_matrix(np.column_stack([np.cross(front_axis,long_axis),front_axis,long_axis]))
    top_down=Rotation.from_euler('x',180,degrees=True)
    if grasp_transform:
        grip_relative,object_relative=grasp_transform
    else:
        grip_relative=np.array([0,0,.028])
        object_relative=top_down.inv()
    rotated=object_goal_rotation*object_relative.inv()
    land_offset=-rotated.apply(grip_relative)
    settle=np.array(spec.get('placementCompensation',[0,0,0]))
    placed=destination+land_offset+settle+[0,0,.018]
    retreat=-rotated.apply([0,0,.15])
    stages=[
        (1.0,origin+[0,0,.19],top_down,.036,'Approach'),
        (2.1,origin+[0,0,.028],top_down,.036,'Descend'),
        (2.8,origin+[0,0,.028],top_down,.003,'Close fingers'),
        (4.1,origin+[0,0,.25],top_down,.003,'Lift'),
        (5.6,destination+[0,0,.27],top_down,.003,'Transfer'),
        (7.1,destination+land_offset+[0,0,.235],rotated,.003,'Turn above table'),
        (7.8,destination+land_offset+[0,0,.235],rotated,.003,'Stabilize grasp'),
        (9.1,placed,rotated,.003,'Place on side'),
        (9.9,placed,rotated,.036,'Release'),
        (11.0,placed+retreat,rotated,.036,'Withdraw'),
        (12.0,placed+retreat+[0,0,.12],rotated,.036,'Settle'),
    ]
    arm_geom_ids=np.array([i for i in range(model.ngeom)
                          if model.geom(i).type==mujoco.mjtGeom.mjGEOM_SPHERE
                          and model.geom_bodyid[i]>0])
    radii=model.geom_size[arm_geom_ids,0]
    def support_clearances():
        centers=data.geom_xpos[arm_geom_ids]
        values=[]
        for support in spec['supports']+spec.get('background',[]):
            rel=np.abs(centers-np.asarray(support['center']))
            if 'size' in support:
                delta=rel-np.asarray(support['size'])/2
            else:
                delta=np.c_[np.linalg.norm(rel[:,:2],axis=1)-support['radius'],
                           rel[:,2]-support['height']/2]
            signed=np.linalg.norm(np.maximum(delta,0),axis=1)+np.minimum(np.max(delta,axis=1),0)
            values.extend(np.maximum(radii+.016-signed,0))
        return np.array(values)
    def solve(target, want, seed):
        def residual(q):
            data.qpos[:7]=q
            mujoco.mj_kinematics(model,data)
            orient=Rotation.from_matrix(want.as_matrix()@data.site_xmat[tcp].reshape(3,3).T).as_rotvec()
            return np.r_[data.site_xpos[tcp]-target,.18*orient,.009*(q-seed),3.0*support_clearances()]
        return least_squares(residual,np.clip(seed,*bounds),bounds=bounds,max_nfev=34,ftol=1e-6).x
    first=stages[0]
    tries=[]
    for sign in (-1,1):
        for q2 in (-1.4,0,1.4):
            seed=x0.copy()
            seed[1]=q2
            seed[3]=sign*abs(seed[3])
            q=solve(first[1],first[2],seed)
            data.qpos[:7]=q
            mujoco.mj_kinematics(model,data)
            tries.append((np.linalg.norm(data.site_xpos[tcp]-first[1]),q))
    q=min(tries,key=lambda a:a[0])[1]
    timeline=[]
    pos,rotation,jaw=first[1:4]
    start=0
    for end,goal,r,j,phase in stages:
        angular=(r*rotation.inv()).as_rotvec()
        for t in np.arange(round(start*FPS),round(end*FPS))/FPS:
            u=(t-start)/(end-start)
            u=u*u*(3-2*u)
            q=solve(pos+u*(goal-pos),Rotation.from_rotvec(angular*u)*rotation,q)
            timeline.append(np.r_[q,jaw+u*(j-jaw),jaw+u*(j-jaw)])
        pos,rotation,jaw=goal,r,j
        start=end
    timeline.append(np.r_[q,jaw,jaw])
    return np.array(timeline),[[s[0],s[4]] for s in stages]

def evaluate(model, controls, spec, offset):
    d=mujoco.MjData(model)
    d.qpos[:9]=controls[0]
    d.qpos[9:11]+=offset
    mujoco.mj_forward(model,d)
    def bid(name):
        return model.geom(name).id
    carton=bid('carton')
    pads={bid('negative_pad'),bid('positive_pad')}
    support2=bid('support_0')
    obstacles={bid('support_0'),bid('support_1')} | {bid(f'context_{i}') for i in range(len(spec.get('background',[])))}
    count=0
    both=0
    rise=float(d.qpos[11])
    obstacle_steps=0
    snapshots=[]
    for step in range(round((len(controls)-1)/FPS/model.opt.timestep)):
        d.ctrl[:]=controls[min(round(d.time*FPS),len(controls)-1)]
        mujoco.mj_step(model,d)
        pairs=[{c.geom1,c.geom2} for c in d.contact]
        contact={p for p in pads if {p,carton} in pairs}
        count+=bool(contact)
        both+=len(contact)==2
        rise=max(rise,float(d.qpos[11]))
        obstacle_steps+=any((obstacles & pair) and carton not in pair and not pair <= obstacles for pair in pairs)
        if step%10==0:
            snapshots.append(d.qpos.copy())
    goal=spec['carton']['goal']
    err=float(np.linalg.norm(d.qpos[9:12]-goal[:3]))
    carton_axis=Rotation.from_quat(d.qpos[12:16],scalar_first=True).as_matrix()[:,2]
    yaw=np.radians(spec['carton'].get('placementYawDeg',0))
    angle_error=float(np.degrees(np.arccos(np.clip(np.abs(carton_axis@[np.cos(yaw),np.sin(yaw),0]),0,1))))
    vertical_local=abs(carton_axis[2])
    supported={carton,support2} in [{c.geom1,c.geom2} for c in d.contact]
    return dict(offset_mm=np.round(np.array(offset)*1000).astype(int).tolist(),end=d.qpos[9:12].round(4).tolist(),
        endpointErrorMm=round(err*1000,1),axisErrorDeg=round(angle_error,1),bothPadContactSeconds=round(both*model.opt.timestep,3),
        supportCollisionSeconds=round(obstacle_steps*model.opt.timestep,3),onTargetSupport=supported,onSide=bool(vertical_local<.2),
        success=bool(supported and vertical_local<.2 and err<.025 and angle_error<15 and obstacle_steps==0 and rise>spec['carton']['initial'][2]+.08)),np.array(snapshots)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('menagerie_arm',type=Path)
    parser.add_argument('--spec',type=Path)
    parser.add_argument('--output',type=Path,default=SITE/'benchmark')
    args=parser.parse_args()
    spec=json.loads(args.spec.read_text()) if args.spec else specifications()
    xml,visual=build(args.menagerie_arm/'iiwa14.xml',spec)
    model=mujoco.MjModel.from_xml_string(xml)
    controls,stages=plan_control(model,spec)
    def observe_grasp(commands,time):
        calibration=mujoco.MjData(model)
        calibration.qpos[:model.nu]=commands[0]
        for _ in range(round(time/model.opt.timestep)):
            calibration.ctrl[:]=commands[round(calibration.time*FPS)]
            mujoco.mj_step(model,calibration)
        mujoco.mj_forward(model,calibration)
        tcp=model.site('grasp').id
        carton=model.body('Milk carton').id
        gripper_rotation=Rotation.from_matrix(calibration.site_xmat[tcp].reshape(3,3))
        carton_rotation=Rotation.from_quat(calibration.xquat[carton],scalar_first=True)
        return (gripper_rotation.inv().apply(calibration.xpos[carton]-calibration.site_xpos[tcp]),
                gripper_rotation.inv()*carton_rotation)
    for time in (4.18,7.75):
        calibrated=observe_grasp(controls,time)
        if np.linalg.norm(calibrated[0])<.085:
            print(f'Simulated grasp transform at {time:g}s',calibrated[0].round(4),flush=True)
            controls,stages=plan_control(model,spec,calibrated)
        else:
            print(f'No stable simulated grasp at {time:g}s',flush=True)
    controls=controls.astype('<f4')
    trials=[]
    for offset in ([0,0],[.005,0],[-.005,0],[0,.005],[0,-.005],[.012,0],[-.012,0],[0,.012],[0,-.012]):
        trial,states=evaluate(model,controls,spec,offset)
        print(trial,flush=True)
        trials.append(trial)
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/'carton.xml').write_text(xml)
    np.array(controls,dtype='<f4').tofile(args.output/'control.bin')
    (args.output/'trial.json').write_text(json.dumps(dict(spec=spec,stages=stages,visual=[
        [model.body(body).id,*attrs] for body,*attrs in visual
    ],base=model.body('base').id,gripper=[model.body(name).id for name in ['carton_gripper','negative_jaw','positive_jaw']],
      object=model.body('Milk carton').id,trials=trials,fps=FPS,steps=len(controls),
      contactGeomIds=dict(carton=model.geom('carton').id,pads=[model.geom(p+'_pad').id for p in ['negative','positive']],
      supports=[model.geom(f'support_{i}').id for i in range(2)],
      obstacles=[model.geom(f'context_{i}').id for i in range(len(spec.get('background',[])))])),indent=2)+'\n')
