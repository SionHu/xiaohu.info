"""Bind all browser model files to the audited native sources and WASM runtime."""
import hashlib,sys,json
from primitives import out,hands,root,approved
from catalog_gate import require,read
import mujoco as mj
folder=out/'web'
files=[out/'manifest.json',root/'generator/export_web.py',root/'trial-engine.mjs',root/'trial-worker.js',root/'paths.mjs',root/'orientation.mjs',
       root.parent/'mujoco.js',root.parent/'mujoco.wasm']
for sku in read(out/'sites.json'):
 approved(sku)
 for n in hands:
  for side in ([0] if sku in ['p123','beef-profile'] else [0,1,-1]):
   path=folder/f'{sku}-{n}-{side}.json'
   files.append(path)
   p=read(path)
   m=mj.MjModel.from_xml_string(p['xml'])
   require(p['engine']==mj.mj_versionString() and p['count']==[m.nq,m.nu,m.nbody,m.ngeom,m.nflexvert],'Stale model')
   require(not m.nmocap and m.actuator_forcelimited.all() and all(t==mj.mjtEq.mjEQ_JOINT for t in m.eq_type),'Invalid drive or attachment')
   require(len(p['fi'])==len(p['limits'])==len(p['speed'])==m.nu-(6 if sku=='p123' else 3),'Missing limit')
   require(m.actuator_trnid[:,0].tolist()==p['adr'],'Wrong drive order')
   require(len(p['plans'])==(2 if sku=='p010' else 1),'Missing keyframes')
   require(all(len(plan['keys'])==9 and len(plan['q'])==m.nq for plan in p['plans']),'Invalid keyframes')
   for plan in p['plans']:
    require(all(a<=plan['keys'][0][j]<=b for j,(a,b) in zip(p['fi'],p['limits'],strict=True)),'Initial pose exceeds joint limits')
   if sku=='beef-profile':require(p['off']==[m.nq-6],'Wrong can offset')
   if sku in ['p123','p062']:require(len(p['off'])==m.nflexvert==len(p['pts']),'Wrong flex offsets')
hashes={str(p.relative_to(root.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
if '--record' in sys.argv:(folder/'manifest.json').write_text(json.dumps(hashes,indent=1)+'\n')
require(read(folder/'manifest.json')==hashes,'Browser inputs changed. Regenerate models and audit before recording.')
print('Validated 33 browser model configurations.')
