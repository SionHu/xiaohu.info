"""Fit the original HOT3D demonstration to two Menagerie iiwa arms."""
import argparse
import copy
import json
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

import mujoco
import numpy as np
import trimesh
from scipy.spatial.transform import Rotation

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('menagerie_arm', type=Path)
parser.add_argument('hands', nargs='*', default=['dex3', 'dex1', 'brainco'])
args = parser.parse_args()
sim = Path(__file__).resolve().parents[1] / 'projects/rgb-to-humanoid/sim'
arm = ET.parse(args.menagerie_arm / 'iiwa14.xml').getroot()
arm_visuals = list(arm.findall('./asset/mesh'))
for asset in arm_visuals:
    name = Path(asset.attrib['file']).stem
    mesh = trimesh.load(args.menagerie_arm / 'assets' / asset.attrib['file'], force='mesh', process=False)
    mesh.export(sim / 'meshes' / f'iiwa-{name}.stl')
shutil.copyfile(args.menagerie_arm / 'LICENSE', sim / 'KUKA-IIWA-LICENSE.txt')

def necessary_body_positions(model, motion, wrists):
    data = mujoco.MjData(model)
    positions, matrices = [], []
    for frame in motion:
        data.qpos[:len(frame)] = frame
        mujoco.mj_kinematics(model, data)
        positions.append(data.xpos[wrists].copy())
        matrices.append(data.xmat[wrists].reshape(2, 3, 3).copy())
    return np.array(positions), np.array(matrices)

def fit(hand):
    stem = 'scene' if hand == 'dex3' else hand
    xml_path = sim / f'{stem}.xml'
    plan = json.loads((sim / ('plan.json' if hand == 'dex3' else f'{hand}.json')).read_text())
    original = mujoco.MjModel.from_xml_path(str(xml_path))
    motion = np.fromfile(sim / ('motion.bin' if hand == 'dex3' else f'{hand}.bin'), dtype='<f4').reshape(-1, original.nq - 42)
    wrists = plan.get('wrists', [23, 37])
    positions, matrices = necessary_body_positions(original, motion, wrists)
    root = ET.parse(xml_path).getroot()
    root.set('model', f'dual_iiwa_{hand}')
    world = root.find('worldbody')
    robot = world.find('body')
    world.remove(robot)
    base = ET.Element('body', name='kuka_chassis', pos='-.27 -.075 .15')
    ET.SubElement(base, 'freejoint', name='chassis_pose')
    ET.SubElement(base, 'inertial', pos='0 0 0', mass='120', diaginertia='6 9 11')
    for side, sign in [('left', 1), ('right', -1)]:
        ET.SubElement(base, 'geom', name=f'{side}_wheel_contact', type='box',
                      size='.24 .06 .025', pos=f'0 {sign*.215} -.125', contype='2', conaffinity='0')
    world.insert(0, base)
    arm_visual = []
    sets = []
    for index, side in enumerate(['left', 'right']):
        iiwa = copy.deepcopy(arm.find('./worldbody/body'))
        iiwa.set('pos', f'.025 {(.219 if index == 0 else -.219)} .27')
        geom_owners = {geom: body for body in iiwa.iter('body') for geom in body.findall('geom')}
        for node in iiwa.iter('body'):
            node.set('name', f"{side}_{node.get('name')}")
            node.attrib.pop('childclass', None)
            for joint in node.findall('joint'):
                number = int(joint.get('name').removeprefix('joint'))
                limit = 3.05433 if number == 7 else 2.0944 if number % 2 == 0 else 2.96706
                joint.attrib.update(name=f'{side}_iiwa_joint_{number}', axis='0 0 1', range=f'{-limit} {limit}')
                joint.attrib.pop('class', None)
        for geom, owner in geom_owners.items():
            if geom.get('class') == 'visual':
                file = f"iiwa-{geom.get('mesh')}.stl"
                arm_visual.append((owner.get('name'), file, geom.get('material', 'gray')))
            owner.remove(geom)
        for node in iiwa.iter('body'):
            for child in list(node):
                if child.tag in ['site', 'light']:
                    node.remove(child)
        wrist = copy.deepcopy(robot.find(f".//body[@name='{side}_wrist_yaw_link']"))
        wrist.attrib.update(pos='0 0 .045', quat='.70710678 0 -.70710678 0')
        for j in wrist.findall('joint'):
            wrist.remove(j)
        end = iiwa.find(f".//body[@name='{side}_link7']")
        end.append(wrist)
        base.append(iiwa)
        sets.append(side)
    xml = ET.tostring(root, encoding='unicode')
    model = mujoco.MjModel.from_xml_string(xml)
    data = mujoco.MjData(model)
    data.qpos[:7] = model.qpos0[:7]
    plan['wrists'] = [model.body(original.body(i).name).id for i in wrists]
    plan['visual'] = [[model.body(name).id, file, [0, 0, 0], .8, '#f57925' if material == 'orange' else '#333c44' if material == 'black' else '#c9ced2']
                      for name, file, material in arm_visual] + [
        [model.body(original.body(i).name).id, file, pos, shade]
        for i, file, pos, shade in plan['visual'] if mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, original.body(i).name) >= 0 and original.body(i).name != 'pelvis']
    plan['embodiment'] = 'kuka'
    new_motion = np.zeros((len(motion), model.nq - 42), dtype='<f4')
    joint_map = [(model.jnt_qposadr[j], original.jnt_qposadr[original.joint(model.joint(j).name).id])
                 for j in range(1, model.njnt - 6) if '_iiwa_joint_' not in model.joint(j).name]
    jp, jr = np.zeros((3, model.nv)), np.zeros((3, model.nv))
    arm_indices = []
    for side in sets:
        joints = np.array([model.joint(f'{side}_iiwa_joint_{n}').id for n in range(1, 8)])
        arm_indices.append((model.jnt_qposadr[joints], model.jnt_dofadr[joints], model.jnt_range[joints]))
    errors = []
    for frame, current in enumerate(motion):
        data.qpos[:7] = model.qpos0[:7]
        for to, source in joint_map:
            data.qpos[to] = current[source]
        for index, (body, (q, v, limits)) in enumerate(zip(plan['wrists'], arm_indices)):
            target, desired = positions[frame, index], matrices[frame, index]
            last = data.qpos[q].copy()
            weight = .17
            starts = [np.array([0, b, 0, e, 0, f, 0]) for b in [-.8, .8]
                      for e in [-1.8, 1.8] for f in [-1., 1.]]
            trials = [last] + starts if frame % 30 == 0 else [last]
            scored = []
            for attempt, trial in enumerate(trials):
                if attempt and scored[0][1] < .045:
                    break
                data.qpos[q] = trial
                for _ in range(55 if attempt else 20):
                    mujoco.mj_kinematics(model, data)
                    mujoco.mj_comPos(model, data)
                    shift = target - data.xpos[body]
                    rotation = Rotation.from_matrix(desired @ data.xmat[body].reshape(3, 3).T).as_rotvec()
                    if np.linalg.norm(shift) < .001 and np.linalg.norm(rotation) < .02:
                        break
                    mujoco.mj_jacBody(model, data, jp, jr, body)
                    jac = np.r_[jp[:, v], weight * jr[:, v]]
                    delta = jac.T @ np.linalg.solve(jac @ jac.T + .003 * np.eye(6), np.r_[shift, weight * rotation])
                    data.qpos[q] = np.clip(data.qpos[q] + np.clip(delta, -.18, .18), limits[:, 0], limits[:, 1])
                mujoco.mj_kinematics(model, data)
                shift = np.linalg.norm(target - data.xpos[body])
                rotation_error = Rotation.from_matrix(desired @ data.xmat[body].reshape(3, 3).T).magnitude()
                scored.append((shift + weight * rotation_error + (.013 * np.linalg.norm(data.qpos[q] - last) if frame else 0), shift, data.qpos[q].copy()))
            _, error, best = min(scored, key=lambda result: result[0])
            data.qpos[q] = best
            errors.append(error)
        new_motion[frame] = data.qpos[:new_motion.shape[1]]
    print(hand, 'wrist position error (m), median / 95th / max', np.quantile(errors, [.5,.95,1]).round(3), flush=True)
    (sim / f'kuka-{hand}.xml').write_text(xml)
    (sim / f'kuka-{hand}.json').write_text(json.dumps(plan, separators=(',', ':')))
    new_motion.tofile(sim / f'kuka-{hand}.bin')

for hand in args.hands:
    fit(hand)
