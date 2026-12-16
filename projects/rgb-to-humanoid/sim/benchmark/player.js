import * as T from 'three';
import {OrbitControls} from '../OrbitControls.js';
import {STLLoader} from '../STLLoader.js';
import loadMuJoCo from '../mujoco.js';

const controls = document.getElementById('controls');
const play = document.getElementById('play');
const resetButton = document.getElementById('reset');
const select = document.getElementById('perturbation');
const time = document.getElementById('time');
const status = document.getElementById('status');
const report = document.getElementById('metrics');
const canvas = document.querySelector('canvas');

async function asset(file, format) {
  const response = await fetch(file);
  if (!response.ok) throw Error(file + ' returned ' + response.status);
  return response[format]();
}
const [mj, xml, run, bytes] = await Promise.all([
  loadMuJoCo(), asset('carton.xml', 'text'), asset('trial.json', 'json'), asset('control.bin', 'arrayBuffer')
]);
const model = mj.MjModel.from_xml_string(xml);
const data = new mj.MjData(model);
const commands = new Float32Array(bytes);
const {spec, stages, fps, steps} = run;
const [gx, gy, gz] = spec.carton.goal;
const end = (steps - 1) / fps;
const initialHeight = spec.carton.initial[2];
const ids = run.contactGeomIds;
const dt = .002;

T.Object3D.DEFAULT_UP.set(0, 0, 1);
const renderer = new T.WebGLRenderer({canvas, antialias: true});
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
renderer.shadowMap.enabled = true;
const scene = new T.Scene();
scene.background = new T.Color(0xe3eaf2);
const camera = new T.PerspectiveCamera(42, 1, .02, 60);
const orbit = new OrbitControls(camera, canvas);
camera.position.set(1.68, -1.54, 1.51);
orbit.target.set(.25, -.10, .72);
orbit.update();
const sunlight = new T.DirectionalLight(0xffead2, 2.3);
sunlight.position.set(-.7, -1.8, 3.8);
sunlight.castShadow = true;
sunlight.shadow.mapSize.set(1024, 1024);
scene.add(sunlight, new T.HemisphereLight(0xe9f1ff, 0xb6a391, 1.5));

const bodies = Array.from({length: model.nbody}, () => {
  const body = new T.Group();
  scene.add(body);
  return body;
});
function shape(parent, geometry, material, position = [0, 0, 0]) {
  const mesh = new T.Mesh(geometry, material.isMaterial || Array.isArray(material)
    ? material : new T.MeshStandardMaterial({color: material}));
  mesh.position.fromArray(position);
  mesh.castShadow = mesh.receiveShadow = true;
  parent.add(mesh);
  return mesh;
}
function box(parent, size, color, position) {
  return shape(parent, new T.BoxGeometry(...size), color, position);
}
function cylinder(parent, radius, height, color, position) {
  return shape(parent, new T.CylinderGeometry(radius, radius, height, 48).rotateX(Math.PI / 2), color, position);
}
const loader = new STLLoader();
const textureLoader = new T.TextureLoader();
const texture = (url) => new Promise((resolve, reject) => textureLoader.load(url, map => {
  map.colorSpace = T.SRGBColorSpace;
  resolve(new T.MeshStandardMaterial({map}));
}, undefined, reject));
const [wood, milk] = await Promise.all([texture('table-surface.jpg'), texture('milk-front.jpg'),
  ...run.visual.map(async ([id, file, offset, , color]) =>
    shape(bodies[id], await loader.loadAsync('../meshes/' + file), color, offset))
]);
box(scene, [10, 10, .035], 0xb8c1ce, [0, 0, -.018]);
const grid = new T.GridHelper(10, 100, 0xc9d1da, 0xe0e7ef);
grid.rotation.x = Math.PI / 2;
grid.position.z = .0005;
scene.add(grid);
for (const support of spec.supports) {
  const [x, y, z] = support.center;
  if (support.size) {
    box(scene, support.size, wood, [x, y, z]);
    for (const dx of [-1, 1]) for (const dy of [-1, 1]) {
      box(scene, [.039, .039, z], 0x424e5f,
        [x + dx * (support.size[0] / 2 - .035), y + dy * (support.size[1] / 2 - .035), z / 2]);
    }
  } else {
    cylinder(scene, support.radius, support.height, wood, [x, y, z]);
    cylinder(scene, .043, z, 0x585d64, [x, y, z / 2]);
  }
}
for (const object of spec.background || []) {
  const {center, size, color, yaw} = object;
  box(scene, size, color, center).rotation.z = yaw || 0;
}
const [bx, by, bz] = spec.armBase ?? [-.16, -.25, .64];
box(scene, [.30, .31, bz], 0x303a47, [bx, by, bz / 2]);
box(bodies[run.gripper[0]], [.13, .046, .03], 0x303942, [0, 0, .019]);
for (const finger of run.gripper.slice(1)) box(bodies[finger], [.014, .042, .068], 0x28333f, [0, 0, .025]);
const red = new T.MeshStandardMaterial({color: spec.carton.color});
const base = new T.MeshStandardMaterial({color: 0x267e74});
box(bodies[run.object], spec.carton.size, [red, red, red, milk, red, base], [0, 0, 0]);
const target = new T.Mesh(new T.RingGeometry(.023, .026, 48), new T.MeshBasicMaterial({color: 0x047e63, side: T.DoubleSide}));
target.position.set(gx, gy, gz - spec.carton.size[1] / 2 + .002);
scene.add(target);

for (const [index, trial] of run.trials.entries()) {
  const [x, y] = trial.offset_mm;
  select.add(new Option(x || y ? `X ${x} mm, Y ${y} mm` : 'Nominal', index));
}
let running = false;
let elapsed = 0;
let maxHeight = 0;
let dualContact = 0;
let supportCollision = 0;
let finalSupport = false;
let previous = performance.now();
let accumulator = 0;
function updateModel() {
  const p = data.xpos;
  const q = data.xquat;
  for (let i = 1; i < bodies.length; i++) {
    bodies[i].position.fromArray(p, 3 * i);
    bodies[i].quaternion.set(q[4 * i + 1], q[4 * i + 2], q[4 * i + 3], q[4 * i]);
  }
}
function measureContacts() {
  let left = false, right = false, collision = false, supported = false;
  const list = data.contact;
  for (let i = 0; i < data.ncon; i++) {
    const c = list.get(i);
    const pair = [c.geom1, c.geom2];
    if (pair.includes(ids.carton)) {
      left ||= pair.includes(ids.pads[0]);
      right ||= pair.includes(ids.pads[1]);
      supported ||= pair.includes(ids.supports[0]);
    } else {
      const obstacles = [...ids.supports, ...ids.obstacles];
      collision ||= pair.some(id => obstacles.includes(id)) && !pair.every(id => obstacles.includes(id));
    }
    c.delete();
  }
  list.delete();
  if (left && right) dualContact += dt;
  if (collision) supportCollision += dt;
  finalSupport = supported;
}
function refresh() {
  updateModel();
  const p = bodies[run.object].position;
  const error = Math.hypot(p.x - gx, p.y - gy, p.z - gz) * 1000;
  const axis = new T.Vector3(0, 0, 1).applyQuaternion(bodies[run.object].quaternion);
  const yaw = (spec.carton.placementYawDeg || 0) * Math.PI / 180;
  const angleError = Math.acos(Math.min(1, Math.abs(axis.x * Math.cos(yaw) + axis.y * Math.sin(yaw)))) * 180 / Math.PI;
  const onSide = Math.abs(axis.z) < .2;
  const passed = finalSupport && onSide && error < 25 && angleError < 15 && maxHeight > initialHeight + .08 && supportCollision < dt / 2;
  time.value = elapsed.toFixed(1) + ' s';
  report.textContent = `Remaining 3D position error ${error.toFixed(1)} mm · Axis error ${angleError.toFixed(1)}° · Both jaws ${dualContact.toFixed(2)} s · Arm–support contact ${supportCollision.toFixed(3)} s`;
  if (elapsed >= end - .0001) status.textContent = passed ? 'Pass · carton supported and within 25 mm' : 'Trial finished · placement or clearance criterion missed';
  else if (elapsed > 0) status.textContent = stages.find(([limit]) => elapsed < limit)?.[1] ?? 'Settling';
  else status.textContent = 'Ready · free carton and actuated robot';
}
function reset() {
  running = false;
  elapsed = dualContact = supportCollision = accumulator = 0;
  finalSupport = false;
  maxHeight = initialHeight;
  mj.mj_resetData(model, data);
  data.qpos.set(commands.subarray(0, model.nu));
  const [dx, dy] = run.trials[Number(select.value)].offset_mm;
  data.qpos[model.nu] += dx / 1000;
  data.qpos[model.nu + 1] += dy / 1000;
  mj.mj_forward(model, data);
  play.textContent = 'Run transfer';
  refresh();
}
controls.addEventListener('submit', event => event.preventDefault());
play.onclick = () => {
  if (elapsed >= end - .0001) reset();
  running = !running;
  play.textContent = running ? 'Pause' : 'Resume';
};
resetButton.onclick = select.onchange = reset;
function animate(timestamp) {
  if (running) {
    accumulator += Math.min(.06, (timestamp - previous) / 1000);
    while (accumulator >= dt && elapsed < end - .0001) {
      const row = Math.min(steps - 1, Math.round(data.time * fps)) * model.nu;
      data.ctrl.set(commands.subarray(row, row + model.nu));
      mj.mj_step(model, data);
      elapsed = data.time;
      measureContacts();
      maxHeight = Math.max(maxHeight, data.qpos[model.nu + 2]);
      accumulator -= dt;
    }
    if (elapsed >= end - .0001) {
      running = false;
      play.textContent = 'Run again';
    }
    refresh();
  }
  previous = timestamp;
  orbit.update();
  renderer.render(scene, camera);
  requestAnimationFrame(animate);
}
new ResizeObserver(() => {
  camera.aspect = canvas.clientWidth / canvas.clientHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(canvas.clientWidth, canvas.clientHeight, false);
}).observe(canvas);
reset();
play.disabled = resetButton.disabled = select.disabled = false;
requestAnimationFrame(animate);
