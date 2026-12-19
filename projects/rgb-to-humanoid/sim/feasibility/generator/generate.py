from run import *
import itertools,re,hashlib
cfg=json.loads(Path(sys.argv[1]).read_text())
sku=cfg['id'];assert re.fullmatch('[a-z0-9-]+',sku)
out=sim/'feasibility'/sku;out.mkdir(parents=True,exist_ok=True)
from assets import compile_can
if cfg.get('geometry')=='tray':
 from tray import mask
 mask(cfg,out)
else:compile_can(cfg,out)
ref=json.loads((sim/'retail/task.json').read_text())
ev=next(e for e in ref['events'] if e['id']==cfg['clip_event'])
assert ev['row']==2
cfg.update(event=ev,engine=mj.__version__,cases=[],sourceHash=ref['sha256'])
def write(name,x):
 (out/name).write_text(json.dumps(x,separators=(',',':'),allow_nan=False))
for n,v in cfg['hands'].items():
 assert n in plans
 for mass in cfg['masses_g']:
  assert 0<mass<=2000
  model=build(n,cfg.get('width_mm',cfg.get('diameter_mm'))/2000,cfg['height_mm']/1000,mass/1000,v['tilt'],profile='tray' if cfg.get('geometry')=='tray' else cfg.get('geometry')=='profile')
  m,rot=model
  if mass==cfg['masses_g'][0]:
   hulls=[]
   for i in np.flatnonzero(m.geom_contype==2):
    a=m.mesh(m.geom_dataid[i]);points=m.mesh_vert[a.vertadr[0]:a.vertadr[0]+a.vertnum[0]]
    points=R.from_quat(np.roll(m.geom_quat[i],-1)).apply(points)+m.geom_pos[i]
    hulls.append([int(m.geom_bodyid[i])-1,points.round(6).tolist(),ConvexHull(points).simplices.flatten().tolist()])
   write(n+'.json',hulls)
  for mu,off in itertools.product(cfg['friction'],cfg['offsets_mm']):
   assert 0<mu<=3
   result,frames=trial(n,model,(v['open'],v['close'],v['center']),mu,off/1000,True)
   idx=len(cfg['cases']);write(str(idx)+'.json',frames)
   cfg['cases'].append(dict(id=idx,hand=n,mass=mass,mu=mu,offset=off,**result))
 print(n,sum(x['status']=='stack' for x in cfg['cases'] if x['hand']==n),flush=True)
write('map.json',cfg)
