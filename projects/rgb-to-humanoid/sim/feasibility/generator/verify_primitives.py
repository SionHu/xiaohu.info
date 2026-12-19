"""Reject incomplete, stale or regraded reference trials and mismatched closure shots."""
from primitives import *
from catalog_gate import require,read
import mujoco,math

sites=read(out/'sites.json')
require(set(sites)=={i['id'] for i in read(root/'inventory.json')['items']},'Inventory mismatch')
files=[root/'hands.json',out/'sites.json']+[root/'generator'/p for p in (
 'primitives.py','primitive_preview.py','run.py','bag_tools.py','bag_check.py','beef-profile.json',
 'p123.py','pillow.py','packaged.py')]
for sku,targets in sites.items():
 path=out/(sku+'.json');preview=out/(sku+'-closure.json')
 files.extend([path,preview])
 data=read(path);shots=read(preview)
 require(data['engine']==mujoco.__version__ and data['sku']==sku and data['mesh']==approved(sku)['signature'],'Wrong model')
 require(len(targets)==len(set(t['name'] for t in targets))==3 and targets==data['sites'] and data['signature']==digest(targets),'Stale annotation')
 keys=list(itertools.product(hands,targets,[.15,.35,.65],[-10,0,10]))
 require(len(data['cases'])==len(keys) and len(shots)==9,'Incomplete grid')
 for (n,t,mu,off),row in zip(keys,data['cases']):
  require([row[k] for k in ('hand','site','mu','offset')]==[n,t['name'],mu,off],'Wrong condition')
  a,b=row['runs']
  for r in (a,b):
   require(all(math.isfinite(r[k]) for k in ('rate','error','lift','held')),'Invalid measurement')
   if sku in ('p123','p062'):require(math.isfinite(r['volume']),'Missing deformation check')
   if r['status']=='stack':
    require(sku=='beef-profile' and not r['deck'] and r['held']>=130 and r['penetration']<=2 and r['error']<=8,'Invalid stack')
   if r['status']=='placed':
    require(r['held']>=145 and r['overlap']<=2 and r['error']<=25,'Invalid placement')
    if sku in ('p010','p046'):require(r['released'] and not r['blocked'] and r['speed']<.1 and r['upright']>.97 and abs(r['gap'])<.005,'Release')
    else:require(r['settleSpeed']<=.1 and r['finalHeight']>=240,'Flex stability')
  reason=('Flex inversion' if min(r.get('volume',1) for r in (a,b))<=0 else
   'Joint speed' if max(a['rate'],b['rate'])>1 else
   'Timestep disagreement' if a['status']!=b['status'] else
   'Bilateral contact' if sku=='p123' and a['status']=='placed' and min(a['bilateral'],b['bilateral'])<145 else '')
  require(row['reason']==reason and row['decision']==('review' if reason else a['status']),'Invalid grading')
  if mu==.35 and off==0:
   shot=next(s for s in shots if s['hand']==n and s['site']==t['name'])
   require(shot['status']==a['status'] and shot['lift']==a['lift'],'Closure mismatch')
   poses,shape,contacts,force,*extra=shot['frame']
   require(poses and shape and force>=0 and all(len(p)==7 for p in poses),'Missing closure')
 print(sku,'verified')
hashes={str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
if '--record' in sys.argv:(out/'manifest.json').write_text(json.dumps(hashes,indent=2)+'\n')
require(hashes==read(out/'manifest.json'),'Re-run benchmark and record manifest')
