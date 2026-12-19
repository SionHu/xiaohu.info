"""Export the existing model XML and pre-contact controller keyframes for the WASM runner."""
import os,sys,json,subprocess
from unittest.mock import patch
from primitives import out,hands,trial,approved
from run import mj,E,specs,np
folder=out/'web'
class Ready(Exception):pass
def export(sku,n,side):
 import p123
 from packaged import make
 xml=[]
 encode=E.tostring
 def capture(*args,**kwargs):
  s=encode(*args,**kwargs);xml.append(s);return s
 plans=[]
 def initial(m,d):
  # Stop at initial forward kinematics, before any contacts can influence control.
  ctx=sys._getframe(1).f_locals
  if 'keys' not in ctx:return forward(m,d)
  adr=m.actuator_trnid[:,0]
  fi=[i for i,j in enumerate(adr) if m.joint(j).name.removeprefix('L_') in specs[n]['limits']]
  assert np.array_equal(adr,m.jnt_dofadr[adr]) and np.array_equal(adr,m.jnt_qposadr[adr])
  speed=[specs[n]['limits'][m.joint(adr[i]).name.removeprefix('L_')]['velocity'] for i in fi]
  if m.nflex:
   off=m.jnt_qposadr[m.body_jntadr[m.flex_vertbodyid]+1].tolist()
  elif sku=='beef-profile':off=[m.nq-6]  # run.trial uses d.qpos[-6] (Y)
  else:off=[int(m.jnt_qposadr[m.body('item').jntadr[0]])+1]
  plans.append(dict(z=z,times=ctx['times'],keys=ctx['keys'].tolist(),q=d.qpos.tolist()))
  meta.update(fi=fi,speed=speed,adr=adr.tolist(),off=off,limits=m.jnt_range[adr[fi]].tolist(),
   pads=[i for i in range(m.nbody) if m.body(i).name.startswith('pad_')],
   item=int(m.flex_vertbodyid.min()) if m.nflex else m.body('item').id,
   count=[m.nq,m.nu,m.nbody,m.ngeom,m.nflexvert],engine=mj.mj_versionString())
  if m.nflex:
   meta.update(cells=np.array(p123.cells).tolist(),pts=p123.pts.tolist(),weights=(m.body_mass[m.flex_vertbodyid]/p123.mass).tolist())
  raise Ready
 forward=mj.mj_forward;meta={}
 with patch.object(E,'tostring',capture),patch.object(mj,'mj_forward',initial):
  for z in ([190,233] if sku=='p010' else [18.415 if sku=='beef-profile' else 160]):
   try:trial((n,dict(x=0,z=z,side=side,name='origin'),.35,0))
   except Ready:pass
   else:raise RuntimeError('Missing controller initialization')
 assert xml and len(plans)>0 and len(meta['fi'])==meta['count'][1]-(6 if sku=='p123' else 3)
 (folder/f'{sku}-{n}-{side}.json').write_text(json.dumps(dict(**meta,plans=plans,xml=xml[-1]),separators=(',',':')))
if __name__=='__main__':
 folder.mkdir(exist_ok=True)
 if len(sys.argv)==1:
  for sku in json.load(open(out/'sites.json')):subprocess.run([sys.executable,__file__,sku],check=True)
 else:
  sku=sys.argv[1];approved(sku)
  os.environ.update(TRIAL_SKU=sku,BAG=sku,BAG_NEW='1',P062_PILLOW='1')
  for n in hands:
   for side in ([0] if sku in ('p123','beef-profile') else [0,-1,1]):export(sku,n,side)
  print(sku)
