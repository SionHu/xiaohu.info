"""Run matched RGB trials and BrainCo feedback ablations, keeping outcome data separate."""
from run import build,trial,mj,sim
from reflex import Reflex
from vision import capture,sensor,estimate
import json,csv,cv2,numpy as np
from pathlib import Path
cfg=json.loads(Path(__import__('sys').argv[1] if len(__import__('sys').argv)>1 else 'beef-pate.json').read_text())
root=sim/'feasibility'/cfg['id'];out=root/'rgb';out.mkdir(exist_ok=True)
base,oracle=[json.loads(p.read_text()) for p in [root/'map.json',root/'adaptive/map.json']]
assert all(base[k]==cfg[k] for k in cfg) and mj.__version__==base['engine']
r,h=cfg.get('width_mm',cfg.get('diameter_mm'))/2000,cfg['height_mm']/1000
captures=capture(cfg['offsets_mm'],r,h,cfg.get('geometry')=='tray')
rows=[];cases=[]
class Audit:
 def __init__(self):
  self.speeds=[];self.loads=[];self.trace=[];self.peak=0;self.last=0
 def __call__(self,k,m,d,s):
  speed=sum(f*v for f,_,v in s)/max(.001,sum(f for f,_,_ in s))
  self.speeds.append(speed)
  force=sum(f for f,_,_ in s)
  self.loads.append(force)
  if force>.1:self.last=k
  if k%40==0:self.trace.append(round(float(speed*1000),2))
  if k>=600 and k<=2250:self.peak=max(self.peak,speed)
  if np.any(d.xfrc_applied) or np.any(d.qfrc_applied) or np.any(d.qfrc_actuator[-12:]):raise RuntimeError('Unexpected external or actuator force')
for hand,v in cfg['hands'].items():
 for mass in cfg['masses_g']:
  model=build(hand,r,h,mass/1000,v['tilt'],profile='tray' if cfg.get('geometry')=='tray' else cfg.get('geometry')=='profile')
  m=model[0]
  assert m.nmocap==0 and all(t==mj.mjtEq.mjEQ_JOINT for t in m.eq_type)
  assert np.all(m.actuator_forcelimited) and np.allclose(m.body_mass[-2:],mass/1000)
  for mu in cfg['friction']:
   for offset in cfg['offsets_mm']:
    i=len(cases);fixed=base['cases'][i];exact=oracle['cases'][i]
    key=dict(id=i,hand=hand,mass=mass,mu=mu,offset=offset)
    assert all(fixed[k]==exact[k]==v for k,v in key.items())
    # Same noisy image for the three hands on each condition.
    seed=1000+i%27
    img=sensor(captures[offset],seed)
    xy=estimate(img,r,h,cfg.get('geometry')=='tray')
    if i<27:assert cv2.imwrite(str(out/f'view-{seed}.png'),img[:,:,::-1])
    args=(hand,model,(v['open'],v['close'],v['center']),mu,offset/1000)
    audit=Audit();reflex=Reflex() if hand=='brainco' else None
    result,frames=trial(*args,save=True,observed=xy,feedback=reflex,audit=audit)
    assert not any(np.any(a) for a in [m.jnt_actfrclimited[-2:]])
    if reflex:
     control=Audit()
     nofb,offframes=trial(*args,save=True,observed=xy,audit=control)
     (out/f'off-{i}.json').write_text(json.dumps(offframes,separators=(',',':'),allow_nan=False))
     nofb.update(speed=control.trace,peakLoad=round(float(max(control.loads)),2),lastContact=control.last)
    else:nofb=result
    errors=np.linalg.norm(xy*1000-[[0,offset],[180,0]],axis=1)
    stats=dict(seed=seed,pickError=round(float(errors[0]),3),targetError=round(float(errors[1]),3),peakSlip=round(float(audit.peak*1000),2),peakLoad=round(float(max(audit.loads)),2),lastContact=audit.last,trigger=reflex.events[0] if reflex and reflex.events else None,withoutFeedback=nofb['status'],uncorrectedLift=nofb['lift'])
    cases.append(dict(**key,**result,**stats,xy_mm=(xy*1000).round(3).tolist(),control=nofb if reflex else None,speed=audit.trace,feedback=reflex.trace if reflex else []))
    (out/f'{i}.json').write_text(json.dumps(frames,separators=(',',':'),allow_nan=False))
    rows.append({**key,'fixed':fixed['status'],'exact':exact['status'],**result,**stats})
 print(hand,sum(c['status']=='stack' for c in cases if c['hand']==hand),flush=True)
assert len(cases)==len(base['cases'])==81
(out/'map.json').write_text(json.dumps(dict(base,cases=cases,strategy='Calibrated overhead simulated RGB + BrainCo tactile reflex. No object guidance. Simulation only.'),separators=(',',':'),allow_nan=False))
with open(out/'comparison.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
