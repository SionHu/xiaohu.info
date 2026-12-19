from run import *
from tray import W,L,H
import itertools
cfg=json.loads(Path('ocean-pate.json').read_text());cfg['hands']=json.loads(Path('can-seed.json').read_text())['hands']
for k in ['diameter_mm','wall_mm','foot_mm','seat_depth_mm','bead_mm','gross_proxy_source']:cfg.pop(k)
cfg.update(id='petites',name='Fancy Feast · Petites',geometry='tray',width_mm=round(W*1000,3),length_mm=round(L*1000,3),height_mm=round(H*1000,3),upc_candidate='050000002528',masses_g=[87,79.4,95],product_url='https://www.kroger.com/p/purina-fancy-feast-petites-wet-cat-food-in-gravy-ocean-whitefish-with-tomato/0005000000252',dimensions_source='https://www.petco.com/product/purina-fancy-feast-petites-ocean-whitefish-entree-with-tomato-gourmet-gravy-wet-cat-food',mass_notes='79.4 g net. 87 g nominal and 95 g stress case are assumptions. Friction unmeasured.',source='Petites Ocean Whitefish with Tomato in Gravy, likely blue twin tray at 5 s. Barcode unconfirmed. Flat stacking transfer.')
report={}
for n,v in cfg['hands'].items():
 if n=='brainco':
  finalists=json.loads(Path('../brainco-tray.json').read_text())
  v.update(finalists[0]['plan'])
  report[n]=finalists
  continue
 m=build(n,W/2,H,.087,v['tilt'],profile='tray')
 op=np.array(v['open']);cl=np.array(v['close'])
 if n=='dex1':
  cl[:]=-.002
  candidates=itertools.product([0,.012,.02,-.02],[-.003,0,.003],[1])
 else:
  op[1:]-=.11
  limits=m[0].jnt_range[m[0].actuator_trnid[3:,0]];op=np.clip(op,*limits.T)
  candidates=itertools.product([-.005,.001,.007],[-.004,.002,.008],[.78,1])
 rows=[]
 for dx,dz,s in candidates:
  center=np.array(v['center'])+m[1].inv().apply([dx,0,dz])
  close=op+s*(cl-op)
  result,_=trial(n,m,(op,close,center),.5,0)
  rows.append(dict(center=center.tolist(),open=op.tolist(),close=close.tolist(),**result))
 def score(a):return (a['status']=='stack',a['status']!='collision',a['held'],a['lift']>80,-a['error'],-a['penetration'])
 best=max(rows,key=score)
 print(n,best,flush=True)
 report[n]=rows
 v.update({k:best[k] for k in ('open','close','center')})
Path('petites.json').write_text(json.dumps(cfg,indent=2))
Path('../petites').mkdir(exist_ok=True)
Path('../petites/planner.json').write_text(json.dumps(report,indent=2))
