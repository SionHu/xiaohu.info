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
const recordedButton = document.getElementById('recorded');
const params = new URLSearchParams(location.search);
const referenceMode = params.get('scene') === 'reference';
const episode = ['kitchen','desk','birdhouse'].includes(params.get('episode')) ? params.get('episode') : '';
const referencePath = episode ? 'reference-' + episode + '/' : 'reference/';
const choice = !episode && params.get('robot') === 'iiwa' ? 'iiwa' : 'gantry';
const dataPath = referenceMode ? referencePath + choice + '/' : '';
const video = document.getElementById('source-rgb');
const videoButton = document.getElementById('rgb');
const roomButton = document.getElementById('room');


async function asset(file, format) {
  const response = await fetch(file);
  if (!response.ok) throw Error(file + ' returned ' + response.status);
  return response[format]();
}
const [mj, xml, run, bytes] = await Promise.all([
  loadMuJoCo(), asset(dataPath+'carton.xml', 'text'), asset(dataPath+'trial.json', 'json'), asset(dataPath+'control.bin', 'arrayBuffer')
]);
const model = mj.MjModel.from_xml_string(xml);
const data = new mj.MjData(model);
const recordedMotion = referenceMode ? await asset(referencePath+'reference-motion.json', 'json') : null;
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
camera.position.set(1.68, -1.66, 1.56);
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
const floor=box(scene, [10, 10, .035], 0xb8c1ce, [0, 0, -.018]);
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
const recordedBodies = new Map();
const contextPoses = [];
function setRecordedPose(group, state) {
  group.position.fromArray(state);
  group.quaternion.set(state[4], state[5], state[6], state[3]);
}
function measuredMesh(parent, raw) {
  const geo = new T.BufferGeometry();
  geo.setAttribute('position', new T.Float32BufferAttribute(raw.vertices, 3));
  const colors = [];
  for (let i = 0; i < raw.colors.length; i += 3) {
    const color = new T.Color().setRGB(raw.colors[i]/255, raw.colors[i+1]/255, raw.colors[i+2]/255, T.SRGBColorSpace);
    colors.push(color.r, color.g, color.b);
  }
  geo.setAttribute('color', new T.Float32BufferAttribute(colors, 3));
  geo.setIndex(raw.faces);
  geo.computeVertexNormals();
  return shape(parent, geo, new T.MeshStandardMaterial({vertexColors: true, roughness: .76}));
}
await Promise.all((spec.background || []).map(async object => {
  const {name, center, size, color, quaternion} = object;
  const group = new T.Group();
  scene.add(group);
  if(referenceMode && object.mesh) measuredMesh(group, await asset(referencePath+object.mesh, 'json'));
  else box(group, size, color, [0,0,0]);
  const state = [...center, ...(quaternion ?? [1,0,0,0])];
  setRecordedPose(group, state);
  contextPoses.push([group, state]);
  recordedBodies.set(name, group);
}));
const fixture = new T.Group();
scene.add(fixture);
let railCarriage, mast, crossbeam;
if(run.robot==='gantry'){
  const color=0x4a5868;
  const z=1.46;
  const xEnds=[-.43,.95], yEnds=[-.9,.54];
  for(const x of xEnds)for(const y of yEnds)box(fixture,[.046,.046,z],color,[x,y,z/2]);
  for(const x of xEnds)box(fixture,[.072,1.54,.06],0x657382,[x,-.18,z]);
  crossbeam=box(fixture,[1.43,.074,.066],0x9cabb9,[.26,-.3,z]);
  railCarriage=box(fixture,[.10,.107,.092],0xf47d22,[0,0,z]);
  mast=box(fixture,[.054,.054,1],color,[0,0,1]);
}else{
  const [bx, by, bz] = spec.armBase ?? [-.16, -.25, .64];
  box(fixture, [.30, .31, bz], 0x303a47, [bx, by, bz / 2]);
}
box(bodies[run.gripper[0]], [.13, .046, .03], 0x303942, [0, 0, .019]);
for (const finger of run.gripper.slice(1)) box(bodies[finger], [.014, .042, .068], 0x28333f, [0, 0, .025]);
const red = new T.MeshStandardMaterial({color: spec.carton.color});
const base = new T.MeshStandardMaterial({color: 0x267e74});
if(referenceMode) measuredMesh(bodies[run.object], await asset(referencePath+'carton-mesh.json', 'json'));
else box(bodies[run.object], spec.carton.size, [red, red, red, milk, red, base], [0, 0, 0]);
recordedBodies.set(spec.objectName || 'carton_milk', bodies[run.object]);
const target = new T.Mesh(new T.RingGeometry(.023, .026, 48), new T.MeshBasicMaterial({color: 0x047e63, side: T.DoubleSide}));
target.position.set(gx, gy, spec.supports[0].center[2] + spec.supports[0].size[2] / 2 + .002);
scene.add(target);

for (const [index, trial] of run.trials.entries()) {
  const [x, y] = trial.offset_mm;
  select.add(new Option(x || y ? `X ${x} mm, Y ${y} mm` : 'Nominal', index));
}
let running = false;
let recordedAt = 0;
let showRecording = false;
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
  if(railCarriage){
    const position=bodies[run.carriage].position;
    railCarriage.position.x=position.x;
    railCarriage.position.y=position.y;
    crossbeam.position.y=position.y;
    mast.scale.z=Math.max(.03,1.46-position.z);
    mast.position.set(position.x,position.y,(1.46+position.z)/2);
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
  const targetAxis = new T.Vector3(Math.cos(yaw), Math.sin(yaw), 0);
  if(spec.carton.goalRotation){
    const [w,x,y,z]=spec.carton.goalRotation;
    targetAxis.set(0,0,1).applyQuaternion(new T.Quaternion(x,y,z,w));
  }
  const angleError = Math.acos(Math.min(1, Math.abs(axis.dot(targetAxis)))) * 180 / Math.PI;
  const onSide = Math.abs(axis.z) < .2;
  let fullOrientation = null;
  if(spec.carton.goalRotation){
    const [w,x,y,z] = spec.carton.goalRotation;
    const wanted = new T.Quaternion(x,y,z,w);
    fullOrientation = bodies[run.object].quaternion.angleTo(wanted)*180/Math.PI;
  }
  const passed = (fullOrientation===null||fullOrientation<15) && finalSupport && (fullOrientation!==null||onSide) && error < 25 && angleError < 15 && maxHeight > initialHeight + .08 && supportCollision < dt / 2;
  time.value = elapsed.toFixed(1) + ' s';
  report.textContent = `Remaining 3D position error ${error.toFixed(1)} mm · ${fullOrientation===null?'Axis':'Orientation'} error ${(fullOrientation??angleError).toFixed(1)}° · Both jaws ${dualContact.toFixed(2)} s · Arm–support contact ${supportCollision.toFixed(3)} s`;
  if (elapsed >= end - .0001) status.textContent = passed ? 'Pass · object supported and within 25 mm' : 'Trial finished · placement or clearance criterion missed';
  else if (elapsed > 0) status.textContent = stages.find(([limit]) => elapsed < limit)?.[1] ?? 'Settling';
  else status.textContent = spec.title ? spec.title+' · ready' : 'Ready · free object and actuated robot';
}
function reset() {
  running = false;
  showRecording = false;
  video.pause();
  video.hidden=true;
  videoButton.hidden=true;
  fixture.visible=true;
  if (recordedMotion) recordedButton.textContent = 'Watch recorded motion';
  for (const body of bodies) body.visible = true;
  for (const [group, state] of contextPoses) setRecordedPose(group, state);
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
  if (showRecording) reset();
  if (elapsed >= end - .0001) reset();
  running = !running;
  play.textContent = running ? 'Pause' : 'Resume';
};
resetButton.onclick = select.onchange = reset;
function animate(timestamp) {
  if(showRecording){
    recordedAt = Math.min(recordedMotion.at(-1).time,recordedAt+Math.min(.07, (timestamp-previous)/1000));
    const frame = recordedMotion[Math.min(recordedMotion.length-1,Math.round(recordedAt*30))];
    for (const [name,state] of Object.entries(frame.objects)) {
      const group=recordedBodies.get(name);
      if(group) setRecordedPose(group,state);
    }
    time.value=frame.time.toFixed(1)+' s';
    if(!video.hidden&&video.readyState>=1&&Math.abs(video.currentTime-frame.time)>.4&&!video.seeking)video.currentTime=frame.time;
    if(recordedAt>=recordedMotion.at(-1).time)video.pause();
  } else if (running) {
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
if(recordedMotion){
  recordedButton.hidden=false;
  recordedButton.onclick=()=>{
    if(showRecording){reset();return;}
    running=false;
    showRecording=true;
    recordedAt=0;
    videoButton.hidden=false;
    video.src=episode==='kitchen'?'../../RGB.mp4':'../episodes/'+(episode||'cartons')+'/RGB.mp4';
    fixture.visible=false;
    recordedButton.textContent='Return to physics trial';
    play.textContent='Run transfer';
    for(let i=0;i<bodies.length;i++)bodies[i].visible=i===run.object;
    status.textContent='HOT3D tracked motion';
    report.textContent='Measured object poses from the annotated recording. Run transfer to return to the actuator-driven trial.';
  };
}
let roomScan;
if(referenceMode&&!episode){
  roomButton.hidden=false;
  roomButton.setAttribute('aria-pressed','false');
  roomButton.onclick=async()=>{
    let enabled=roomButton.getAttribute('aria-pressed')!=='true';
    roomButton.disabled=true;
    try{
      if(enabled&&!roomScan){
        const cloud=await asset(referencePath+'room-points.json','json');
        const geom=new T.BufferGeometry();
        geom.setAttribute('position',new T.Float32BufferAttribute(cloud.positions,3));
        const colors=new Float32Array(cloud.colors.length);
        const linear=new Float32Array(256);
        for(let i=0;i<256;i++){
          const s=i/255;
          linear[i]=s<=.04045?s/12.92:Math.pow((s+.055)/1.055,2.4);
        }
        for(let i=0;i<cloud.colors.length;i++)colors[i]=linear[cloud.colors[i]];
        geom.setAttribute('color',new T.BufferAttribute(colors,3));
        roomScan=new T.Points(geom,new T.PointsMaterial({size:.019,vertexColors:true,transparent:true,opacity:.75}));
        scene.add(roomScan);
      }
      if(roomScan)roomScan.visible=enabled;
      floor.visible=grid.visible=!enabled;
      roomButton.textContent=enabled?'Hide room scan':'Room scan';
      roomButton.setAttribute('aria-pressed',String(enabled));
    }catch(error){
      console.error(error);
      roomButton.textContent='Room scan unavailable';
    }finally{roomButton.disabled=false;}
  };
}
videoButton.onclick=()=>{
  video.hidden=!video.hidden;
  if(video.hidden){video.pause();return;}
  if(video.readyState>=1)video.currentTime=recordedAt;
  else video.addEventListener('loadedmetadata',()=>{video.currentTime=recordedAt;},{once:true});
  video.play().catch(()=>{});
};
play.disabled = resetButton.disabled = select.disabled = false;
requestAnimationFrame(animate);
