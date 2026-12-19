"""Repeat the RGB benchmark at 0.5 ms physics steps, retaining 5 ms controller ticks."""
from run import *
from vision import estimate
from reflex import Reflex
import cv2,csv
root=sim/'feasibility'/(sys.argv[1] if len(sys.argv)>1 else 'beef-pate')/'rgb'
cfg=json.loads((root/'map.json').read_text())
r,h=cfg.get('width_mm',cfg.get('diameter_mm'))/2000,cfg['height_mm']/1000
rows=[];last=None
for c in cfg['cases']:
 n=c['hand'];v=cfg['hands'][n]
 if (n,c['mass'])!=last:
  model=build(n,r,h,c['mass']/1000,v['tilt'],profile='tray' if cfg.get('geometry')=='tray' else cfg.get('geometry')=='profile');model[0].opt.timestep=.0005;last=(n,c['mass'])
 xy=estimate(cv2.imread(str(root/('view-%d.png'%c['seed'])))[:,:,::-1],r,h,cfg.get('geometry')=='tray')
 res,_=trial(n,model,(v['open'],v['close'],v['center']),c['mu'],c['offset']/1000,observed=xy,feedback=Reflex() if n=='brainco' else None,substeps=2)
 off=trial(n,model,(v['open'],v['close'],v['center']),c['mu'],c['offset']/1000,observed=xy,substeps=2)[0] if n=='brainco' else res
 rows.append([c['id'],n,c['status'],res['status'],c['error'],res['error'],c['penetration'],res['penetration'],off['status'],off['error']])
with open(root/'stability.csv','w') as f:
 w=csv.writer(f,lineterminator='\n');w.writerow(['id','hand','status_1ms','status_0.5ms','error_1ms_mm','error_0.5ms_mm','overlap_1ms_mm','overlap_0.5ms_mm','off_status_0.5ms','off_error_0.5ms_mm']);w.writerows(rows)
print('Pass/fail changes',sum((a=='stack')!=(b=='stack') for _,_,a,b,*_ in rows))
