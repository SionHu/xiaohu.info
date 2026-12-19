"""Release audit. Run from generator in a fresh interpreter."""
from catalog_gate import require,root,read
import os,sys,csv,hashlib,subprocess,json
from collections import Counter
import numpy as np
from surfaces import export
from pathlib import Path
os.environ.update(BAG='p062',BAG_NEW='1')
def compiled():
 from p123 import make,mass
 records=[]
 for hand in ['dex1','dex3','brainco']:
  for side in [-1,0,1]:
   m,_=make(hand,side=side)
   start=min(m.flex_vertbodyid)
   require(np.isclose(m.body_mass[m.flex_vertbodyid].sum(),.23133),'Mass')
   require(m.nmocap==0 and m.nflex==1 and m.flex_radius[0]==.004,'Flex radius or mocap')
   record={}
   for name in ('geom_friction geom_contype geom_conaffinity geom_condim geom_priority geom_solref geom_solimp geom_size geom_pos geom_quat geom_dataid mesh_vert mesh_face flex_radius flex_friction flex_solref flex_solimp flex_selfcollide flex_condim flex_contype flex_conaffinity flex_damping actuator_forcerange actuator_forcelimited actuator_gainprm actuator_biasprm actuator_ctrlrange eq_data eq_type').split():
    record[name]=getattr(m,name).tolist()
   for name in ['body_mass','body_inertia','body_pos','body_quat']:
    record[name]=getattr(m,name)[:start].tolist()
   for name in ['jnt_axis','jnt_range','jnt_stiffness','jnt_actfrcrange']:
    record[name]=getattr(m,name)[:m.body_jntadr[start]].tolist()
   record['gravity']=m.opt.gravity.tolist()
   record['solver']=[int(m.opt.integrator),int(m.opt.solver),int(m.opt.iterations),m.opt.tolerance]
   records.append({name:hashlib.sha256(json.dumps(value).encode()).hexdigest() for name,value in record.items()})
 return records

def check_models():
 sets=[json.loads(subprocess.check_output([sys.executable,__file__,'--compiled'],env=dict(os.environ,P062_PILLOW=v))) for v in ['0','1']]
 for i,(a,b) in enumerate(zip(*sets,strict=True)):
  require(a==b,'Model mismatch '+str(i)+' '+str([k for k in a if a[k]!=b[k]]))
 print('9 compiled pairs match across',len(sets[0][0]),'protected fields',flush=True)

def review(c,minimum):
 return 'Mesh inversion' if minimum<=0 else 'Joint speed above limit' if max(c['rate'],c['repeatRate'])>1 else 'Timestep disagreement' if c['status']!=c['repeat'] else ''

def verify():
 from pillow_sweep import dest,base,pts,cells,volumes,mj
 data=read(dest/'map.json')
 require(data['engine']==base['engine']==mj.__version__,'Engine changed')
 require(len(data['cases'])==len(base['cases'])==270,'Missing trials')
 require(data['points']==pts.tolist() and data['cells']==np.array(cells).tolist(),'Flex topology')
 saved=read(dest.parent/'surfaces.json')
 for version,mesh in export().items():
  current=saved[version]
  require(current['layers']==mesh['layers'] and current['boundary']==mesh['boundary'] and current['points']==mesh['points'],'Stale surface geometry')
  # BLAS implementations round the barycentric solve differently on Linux and macOS.
  for a,b in zip(current['targets'],mesh['targets'],strict=True):
   for u,v in zip(a,b,strict=True):
    require(u['face']==v['face'] and all(np.allclose(u[k],v[k],rtol=0,atol=1e-12) for k in ['w','p']),'Stale target')
 tools=read(dest.parent/'revised/rig.json')
 rest=volumes(pts[None])
 require(np.min(abs(rest))>1e-10,'Degenerate rest tetrahedron')
 rows=[];seen=set()
 for i,(old,new) in enumerate(zip(base['cases'],data['cases'],strict=True)):
  key={k:old[k] for k in ('id','hand','site','region','x','height','side','mu','offset')}
  require(i==old['id'] and all(new[k]==v for k,v in key.items()),'Mismatch '+str(i))
  seen.add(tuple(new[k] for k in ['hand','site','mu','offset']))
  frames=read(dest/f'{i}.json')
  require(len(frames)==75,'Truncated replay')
  tool=tools[new['hand']]
  for hand,points,contacts,normal,pads in frames:
   require(len(hand)==tool['links'] and len(pads)==len(tool['pads']) and len(points)==105 and normal<=new['force'],'Rig mismatch')
  v=np.array([f[1] for f in frames])
  require(np.isfinite(v).all(),'Nonfinite position')
  minimum=float((volumes(v)/rest).min())
  require(round(minimum,6)==new['minSignedVolumeRatio'],'Stale volumes')
  common=review(new,minimum)
  flag=review(new,min(minimum,new['min5ms'],new['repeatMin5ms']))
  require(flag==new['flag'] and new['decision']==('review' if flag else new['status']),'Review status')
  require(new['lifted']==(not flag and min(new['lift'],new['repeatLift'])>=20),'Lift mismatch')
  if new['decision']=='placed':
   require(new['repeat']=='placed' and new['held']>=145 and new['overlap']<=2 and new['repeatOverlap']<=2 and new['error']<=25 and new['finalHeight']>=240 and new['settleSpeed']<=.1,'Invalid placement')
  row=dict(key)
  for label,c in [('original',old),('rounded',new)]:
   for field in ['decision','flag','lifted','lift','held','force','error','overlap','minSignedVolumeRatio','repeat','rate','repeatRate']:
    row[label+'_'+field]=c[field]
   row[label+'_verifiedLift']=c['lifted'] and c['decision']!='overlap'
  row.update(rounded_review_50ms=common,rounded_min_5ms=new['min5ms'],rounded_repeat_min_5ms=new['repeatMin5ms'])
  rows.append(row)
 require(len(seen)==270,'Duplicate condition')
 with (dest/'paired.csv').open('w') as f:
  w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n');w.writeheader();w.writerows(rows)
 for n in ['dex1','dex3','brainco']:
  group=[c for c in data['cases'] if c['hand']==n]
  print(n,sum(c['lifted'] and c['decision']!='overlap' for c in group),Counter(c['decision'] for c in group),Counter(c['flag'] for c in group))
  print('placements',[c['id'] for c in group if c['decision']=='placed'])
 print('Common checks',Counter(c['rounded_review_50ms'] for c in rows))
 print('Side reviews',sum(bool(c['side'] and c['rounded_flag']) for c in rows))

if __name__=='__main__':
 if '--compiled' in sys.argv:print(json.dumps(compiled()))
 else:
  check_models()
  if '--models' not in sys.argv:verify()
