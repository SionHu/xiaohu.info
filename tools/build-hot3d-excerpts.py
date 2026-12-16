"""Build interactive RGB-authored episodes for the G1 and dual-iiwa rigs."""
import copy
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import mujoco
import numpy as np
from scipy.spatial.transform import Rotation

folder = Path(__file__).resolve().parent
sim = folder.parent / 'projects/rgb-to-humanoid/sim'
scenes = json.loads((folder / 'hot3d-excerpts.json').read_text())
rigs = {'dex3': ('scene', 'plan', 'motion'), **{name: (name,)*3 for name in
        ['dex1','brainco','kuka-dex3','kuka-dex1','kuka-brainco']}}
fps = 25

def numbers(values):
    return ' '.join(str(x) for x in values)

def cubic(value):
    value = np.clip(value, 0, 1)
    return value * value * (3 - 2 * value)

def prop_pose(action, t):
    _, start, end, _, _, points = action
    u = np.clip((t-start)/(end-start), 0, 1)*(len(points)-1)
    i = min(int(u), len(points)-2)
    a = cubic(u-i)
    return np.array(points[i])*(1-a)+np.array(points[i+1])*a

def compile_scene(scene, xml_file, groups):
    tree = ET.parse(xml_file)
    world = tree.find('worldbody')
    for child in list(world):
        if child.tag == 'body' and child is not world.find('body'):
            world.remove(child)
        if child.tag == 'geom' and child.get('name') != 'floor':
            world.remove(child)
    for support in scene['supports']:
        attr = dict(type='box', size=numbers(np.array(support.get('size', [0,0,0]))/2))
        if 'radius' in support:
            attr = dict(type='cylinder', size=numbers([support['radius'],support['height']/2]))
        ET.SubElement(world,'geom',pos=numbers(support['center']), friction='1 .005 .001', **attr)
    # The original engine reserves world geoms 0–3, then two chassis/sole geoms.
    ET.SubElement(world,'geom',type='sphere',size='.01',pos='0 0 -1',contype='0',conaffinity='0')
    for i, prop in enumerate(scene['props']):
        body = ET.SubElement(world, 'body', name=prop['name'], pos=numbers(prop['initial'][:3]))
        ET.SubElement(body,'freejoint')
        x,y,z = np.array(prop['size'])/2
        cylinder = prop['shape'] in ('mug','cylinder')
        shape, sizes = ('cylinder',[x,z]) if cylinder else ('box',[x,y,z])
        ET.SubElement(body,'geom',type=shape,size=numbers(sizes),
                      mass='.16',contype=str(1|(8<<i)),friction='1 .005 .001')
    for geom in world.find('body').iter('geom'):
        if 'pad' in geom.get('name',''):
            geom.set('conaffinity', str(sum(8<<i for i in range(groups))))
    return ET.tostring(tree.getroot(),encoding='unicode')

def make(scene_id, scene, rig, sources):
    xml_name, plan_name, motion_name = sources
    orig = mujoco.MjModel.from_xml_path(str(sim/f'{xml_name}.xml'))
    plan = json.loads((sim/f'{plan_name}.json').read_text())
    original_motion = np.fromfile(sim/f'{motion_name}.bin',dtype='<f4').reshape(-1,orig.nq-42)
    xml = compile_scene(scene, sim/f'{xml_name}.xml',len(scene['props']))
    model = mujoco.MjModel.from_xml_string(xml)
    data = mujoco.MjData(model)
    stride = model.nq-7*len(scene['props'])
    assert stride == original_motion.shape[1]
    positions = plan.get('wrists',[23,37])
    centers = np.array(plan.get('centers',[[.134,-.049,0],[.134,.049,0]]))
    arm_joints = []
    for wrist in positions:
        ids = []
        body = wrist
        while body>1:
            names = range(model.body_jntadr[body],model.body_jntadr[body]+model.body_jntnum[body])
            ids.extend(j for j in names if any(key in model.joint(j).name for key in ('shoulder','elbow','wrist','_iiwa_joint_')))
            body = model.body_parentid[body]
        arm_joints.append(np.array(ids,dtype=int))
    # A pose leading into the first original transfer provides a planted configuration.
    baseline = original_motion[min(35,len(original_motion)-1)].copy()
    data.qpos[:stride] = baseline
    mujoco.mj_kinematics(model,data)
    idle = data.xpos[positions].copy()
    target_rotations = [Rotation.from_euler('z',angle,degrees=True).as_matrix() for angle in [-12,12]]
    # Keep fingers fixed at a grip-shaped sample from the original motion.
    for side,index in [('left',95),('right',85)]:
        for j in range(1,model.njnt-len(scene['props'])):
            name=model.joint(j).name.lower()
            if name.startswith(side) and any(word in name for word in ('thumb','index','middle','ring','pinky','finger')):
                addr=model.jnt_qposadr[j]
                baseline[addr] = original_motion[index,addr]
    data.qpos[:stride]=baseline
    output = []
    contact_errors = []
    jp,jr = np.zeros((3,model.nv)),np.zeros((3,model.nv))
    for frame in range(round(scene['duration']*fps)+2):
        t=frame/fps
        for l,wrist in enumerate(positions):
            desired=target_rotations[l]
            target=idle[l].copy()
            active = next((action for action in scene['actions'] if action[3]==l and action[1]-.6<=t<=action[2]+.6),None)
            if active:
                object_target=prop_pose(active,t)[:3]
                amount=cubic((t-active[1]+.6)/.6)*cubic((active[2]+.6-t)/.6)
                target=(1-amount)*target+amount*(object_target-desired@centers[l])
            joints=arm_joints[l]
            q,v=model.jnt_qposadr[joints],model.jnt_dofadr[joints]
            limits=model.jnt_range[joints]
            last=data.qpos[q].copy()
            for _ in range(25):
                mujoco.mj_kinematics(model,data)
                mujoco.mj_comPos(model,data)
                offset=target-data.xpos[wrist]
                orient=Rotation.from_matrix(desired@data.xmat[wrist].reshape(3,3).T).as_rotvec()
                if np.linalg.norm(offset)<.002 and np.linalg.norm(orient)<.05:
                    break
                mujoco.mj_jacBody(model,data,jp,jr,wrist)
                jac=np.r_[jp[:,v],.08*jr[:,v]]
                delta=jac.T@np.linalg.solve(jac@jac.T+.002*np.eye(6),np.r_[offset,.08*orient])
                data.qpos[q]=np.clip(data.qpos[q]+np.clip(delta,-.15,.15),limits[:,0],limits[:,1])
            if frame:
                data.qpos[q]=last+np.clip(data.qpos[q]-last,-.14,.14)
            if active and active[1]<=t<=active[2]:
                mujoco.mj_kinematics(model,data)
                contact_errors.append(np.linalg.norm(prop_pose(active,t)[:3]-data.xpos[wrist]-data.xmat[wrist].reshape(3,3)@centers[l]))
        output.append(data.qpos[:stride].copy())
    plan.update(title=scene['title'],source=scene['source'],duration=scene['duration'],fps=fps,
                supports=scene['supports'],objects=scene['props'],staticBodies=0,
                names=[p['name'] for p in scene['props']],
                H=[p['size'][2]*50 for p in scene['props']],
                events=[dict(i=i,t=t,u=u,title=title,pts=[[x*100,y*100,(z-.76)*100,r] for x,y,z,r in points])
                        for i,t,u,_hand,title,points in scene['actions']])
    directory=sim/'episodes'/scene_id
    directory.mkdir(parents=True,exist_ok=True)
    (directory/f'{rig}.xml').write_text(xml)
    (directory/f'{rig}.json').write_text(json.dumps(plan,separators=(',',':')))
    np.array(output,dtype='<f4').tofile(directory/f'{rig}.bin')
    print(scene_id,rig,'median/p95 gripper target error (cm)',np.round(np.quantile(contact_errors,[.5,.95])*100,1),flush=True)

for scene_id, scene in scenes.items():
    for rig,sources in rigs.items():
        make(scene_id,scene,rig,sources)
