"""Audit frozen physical inputs, matched grids, precomputed finger commands and rollout results."""
from primitives import *
from catalog_gate import read,require
from mesh_gate import approved
from directional import entries
from orientation import choices,rank
import mujoco as mj,numpy as np,csv,io
dest=out.parent/'strategies'
scripts=['hand_fit.py','human_hand.py','extract_landmarks.py','contact_plans.py','browser_contacts.py','strategy_sweep.py','support_planner.py','directional.py','orientation.py','wrist_frames.py']
files=[dest/'wrists.json',root/'orientation.mjs',out/'manifest.json',out/'web/manifest.json',root/'contact-ik.mjs',dest/'priors.json',dest/'excerpts.json',dest/'contacts.json',root.parent/'retail/vision/hand.task']+[root/'generator'/k for k in scripts]
subprocess.run([sys.executable,'wrist_frames.py'],check=True)
prior=read(dest/'priors.json')
catalog=read(out/'sites.json')
require(set(prior)==set(catalog),'Missing HuRo input')
pose_buf=io.StringIO()
poses_csv=csv.writer(pose_buf,lineterminator='\n')
poses_csv.writerow(['sku','hand','target','direction','fit','roll_deg','pitch_deg','yaw_deg','selected','mu','offset_mm','decision','reason','worst_hold','min_lift_mm','max_error_mm','score'])
probe_buf=io.StringIO()
probes_csv=csv.writer(probe_buf,lineterminator='\n')
probes_csv.writerow(['sku','hand','target','direction','fit','selected','mu','offset_mm','decision','score','support_ratio','contact_fraction','path_cost'])
buf=io.StringIO()
csvout=csv.writer(buf,lineterminator='\n')
csvout.writerow(['sku','strategy','hand','target','approach','friction','offset_mm','decision','review_reason']+[k+'_'+dt for dt in ['1ms','0.5ms'] for k in ['outcome','lift_mm','held','peak_speed_ratio','overlap_mm','error_mm']])
for sku,sites in catalog.items():
 pathFile=dest/(sku+'-paths.json')
 paths=read(pathFile);files.append(pathFile)
 poseFile=dest/(sku+'-poses.json')
 poses=read(poseFile);files.append(poseFile)
 fixed=read(out/(sku+'.json'))
 plans=read(dest/(sku+'-plans.json'));files.append(dest/(sku+'-plans.json'))
 require(prior[sku]['seconds']==read(dest/'excerpts.json')[sku]['seconds'],'Wrong source')
 p=np.array(prior[sku]['points'])
 require(p.shape==(2,21,3) and np.isfinite(p).all() and np.linalg.norm(p[0]-p[1])>0,'Invalid hand')
 for n in hands:
  bounds=np.array(read(out/'web'/f'p046-{n}-0.json')['limits'])
  human=np.array(prior[sku][n])
  require(human.shape==(2,len(bounds)) and np.all(human>=bounds[:,0]) and np.all(human<=bounds[:,1]),'Invalid human prior')
  require(len(paths[n])==3,'Missing directional targets')
  for site,plan in zip(sites,paths[n],strict=True):
   probes=plan['probes']
   expected=[(label,entry,fit) for label,entry in entries(sku,site) for fit in ('contact','neutral blend')]
   require(plan['site']==site and len(probes)==plan['screen']['candidates']==6,'Unequal search budget')
   for candidate,(label,entry,fit) in zip(probes,expected,strict=True):
    require(candidate['direction']==label and candidate['fit']==fit and np.allclose(candidate['entry'],entry,atol=1e-10),'Unexpected approach')
    for key in ['open','close']:
     q=np.array(candidate[key])
     require(q.shape==bounds[:,0].shape and np.all((bounds[:,0]<=q)&(q<=bounds[:,1])),'Joint limits')
    require(np.all(np.abs(candidate['shift'])<=[.002 if sku=='p123' else .009,.012,.012]),'Excessive wrist adjustment')
    a=candidate['screen']
    require(a['mu']==.48 and np.isfinite(a['score']) and -1<=a['support']<=1 and 0<=a['contact']<=1,'Invalid probe')
   winner=max(probes,key=lambda r:r['screen']['score'])
   require(all(plan[k]==v for k,v in winner.items()),'Winner mismatch')
   for probe in probes:
    a=probe['screen']
    probes_csv.writerow(['P118' if sku=='beef-profile' else sku.upper(),n,site['name'],probe['direction'],probe['fit'],int(probe is winner),a['mu'],0,a['decision'],a['score'],a['support'],a['contact'],a['pathCost']])
   raw=read(out/'web'/f"{sku}-{n}-{site['side']}.json")
   require(len(plan['initial'])==max(raw['adr'])+2 and np.isfinite(plan['initial']).all(),'Bad initial pose')
   require(all(v==raw['plans'][0]['q'][j] for j,v in enumerate(plan['initial']) if j>=min(raw['off'])-1),'Changed object state')
  for baseline,plan in zip(paths[n],poses[n],strict=True):
   require(all(baseline[key]==plan[key] for key in baseline if key!='probes'),'Path or fit changed during wrist search')
   trials=plan['orientations']
   require([tuple(r['angle']) for r in trials]==choices(sku),'Incomplete orientation grid')
   best=max(trials,key=lambda r:r['score'])
   require(best['angle']==plan['angle'],'Wrong wrist pose selected')
   for r in trials:
    a,b=r['runs']
    require(r['mu']==.48 and r['offset']==0,'Unexpected wrist planning condition')
    require(r['held']==min(a['held'],b['held']) and r['lift']==min(a['lift'],b['lift']) and r['error']==max(a['error'],b['error']),'Bad planning metrics')
    require(rank(r['decision'],r['held'],r['lift'],r['error'])==r['score'],'Bad planning rank')
    flag=('Flex inversion' if min(a.get('volume',1),b.get('volume',1))<=0 else 'Joint speed' if max(a['rate'],b['rate'])>1 else 'Timestep disagreement' if a['status']!=b['status'] else 'Bilateral contact' if sku=='p123' and a['status']=='placed' and min(a['bilateral'],b['bilateral'])<145 else '')
    require(r['reason']==flag and r['decision']==('review' if flag else a['status']),'Invalid wrist probe decision')
    poses_csv.writerow(['P118' if sku=='beef-profile' else sku.upper(),n,plan['site']['name'],plan['direction'],plan['fit'],*r['angle'],int(r is best),r['mu'],r['offset'],r['decision'],flag,r['held'],r['lift'],r['error'],r['score']])
  for method in ['contact','huro']:
   for i,plan in enumerate(plans[method][n]):
    s=sites[i]
    raw=read(out/'web'/f"{sku}-{n}-{s['side']}.json")
    start=raw['plans'][int(sku=='p010' and s['z']==233)]['keys'][0]
    if method=='contact':
     require(plan['open']==start[3:3+len(bounds)],'Changed pregrasp')
    else:
     screen=plan['screen']
     require(plan['site']==s and screen['mu']==.48 and 1<=screen['candidates']<=4,'Missing offline screening')
     require(-1<=screen['support']<=1 and 0<=screen['contact']<=1 and np.isfinite(screen['score']),'Invalid support')
     require(np.all(plan['open']>=bounds[:,0]) and np.all(plan['open']<=bounds[:,1]),'Invalid preshape')
     require(len(plan['initial'])==max(raw['adr'])+2 and np.isfinite(plan['initial']).all(),'Invalid initial pose')
     require(all(v==raw['plans'][0]['q'][j] for j,v in enumerate(plan['initial']) if j>=min(raw['off'])-1),'Changed object state')
    require(np.all(np.abs(plan['shift'])<=[.002 if sku=='p123' else .009,.012,.012]),'Excessive wrist adjustment')
    require(np.all(plan['close']>=bounds[:,0]) and np.all(plan['close']<=bounds[:,1]),'Joint commands outside bounds')
    require(plan['target']==plans['contact'][n][i]['target'],'Changed contact objective')
 for method in ('fixed','contact','huro','directional','orientation'):
  if method=='fixed':report=fixed
  else:
   path=dest/(sku+'-'+method+'.json');report=read(path);files.append(path)
   require(report['method']==method,'Wrong method')
   if method=='orientation':require(report['planHash']==digest(poses),'Wrist plans changed after scoring')
   if method=='directional':require(report['planHash']==digest(paths),'Directional plans changed after scoring')
   if method=='huro':
    require(report['planHash']==hashlib.sha256((dest/(sku+'-plans.json')).read_bytes()).hexdigest(),'Plans changed after scoring')
  require(report['sku']==sku and report['sites']==sites and report['mesh']==approved(sku)['signature'] and report['engine']==mj.mj_versionString(),'Wrong source model')
  require(len(report['cases'])==81,'Missing trials')
  for row,c in zip(report['cases'],fixed['cases']):
   require(all(row[k]==c[k] for k in ('site','hand','mu','offset')),'Mismatched condition')
   if method!='fixed' and c['mu']==.35 and c['offset']==0:
    frame=row['frame'];require(len(frame[0])>0 and np.isfinite(np.array(frame[0])).all() and frame[3]>=0,'Missing closure')
   a,b=row['runs']
   for r in [a,b]:
    require(np.isfinite([r['rate'],r['lift'],r['error'],r['held']]).all(),'Invalid measurements')
    if sku in ['p123','p062']:require(np.isfinite(r['volume']),'Missing mesh check')
    if r['status']=='placed':
     require(r['overlap']<=2 and r['held']>=145 and r['error']<=25,'Invalid placement')
     if sku in ['p046','p010']:require(r['released'] and r['speed']<.1 and r['upright']>.97 and abs(r['gap'])<.005 and not r['blocked'],'Invalid release')
     else:require(r['settleSpeed']<=.1 and r['finalHeight']>=240,'Unsettled flex')
    if r['status']=='stack':
     require(sku=='beef-profile' and not r['deck'] and r['held']>=130 and r['penetration']<=2 and r['error']<=8,'Invalid stack')
   flag=('Flex inversion' if min(r.get('volume',1) for r in (a,b))<=0 else 'Joint speed' if max(a['rate'],b['rate'])>1 else
         'Timestep disagreement' if a['status']!=b['status'] else
         'Bilateral contact' if sku=='p123' and a['status']=='placed' and min(a['bilateral'],b['bilateral'])<145 else '')
   require(row['reason']==flag and row['decision']==('review' if flag else a['status']),'Invalid score')
   site=next(s for s in sites if s['name']==row['site'])
   approach=paths[c['hand']][sites.index(site)]['direction'] if method in ('directional','orientation') else ['left','top','right'][site['side']+1]
   csvout.writerow(['P118' if sku=='beef-profile' else sku.upper(),method,c['hand'],c['site'],approach,c['mu'],c['offset'],row['decision'],flag]+[v for r in [a,b] for v in (r['status'],r['lift'],r['held'],r['rate'],r.get('overlap',r.get('penetration')),r['error'])])
  print(sku,method,[(n,sum(x['decision'] in ('placed','stack') and x['hand']==n for x in report['cases'])) for n in hands])
files.append(dest/'orientations.csv')
if '--record' in sys.argv:files[-1].write_text(pose_buf.getvalue())
require(files[-1].read_text()==pose_buf.getvalue(),'Stale wrist probes')
files.append(dest/'probes.csv')
if '--record' in sys.argv:files[-1].write_text(probe_buf.getvalue())
require(files[-1].read_text()==probe_buf.getvalue(),'Stale planning CSV')
files.append(dest/'comparison.csv')
if '--record' in sys.argv:files[-1].write_text(buf.getvalue())
require(files[-1].read_text()==buf.getvalue(),'Stale CSV')
hashes={str(p.relative_to(root.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
if '--record' in sys.argv:(dest/'manifest.json').write_text(json.dumps(hashes,indent=1)+'\n')
require(hashes==read(dest/'manifest.json'),'Regenerate and revalidate the strategy grid')
subprocess.run([sys.executable,'verify_canonical.py'],check=True)
subprocess.run([sys.executable,'verify_refit.py'],check=True)
subprocess.run([sys.executable,'verify_strain.py'],check=True)
subprocess.run([sys.executable,'verify_hold.py'],check=True)
subprocess.run([sys.executable,'verify_stationary.py'],check=True)
subprocess.run([sys.executable,'p123_lab.py','smoke'],check=True)
subprocess.run([sys.executable,'verify_can.py'],check=True)
subprocess.run([sys.executable,'atlas_audit.py'],check=True)
