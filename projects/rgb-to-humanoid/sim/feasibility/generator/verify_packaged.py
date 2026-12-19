"""Audit paired results against every planned condition, saved pose set and source input."""
from catalog_gate import root,read,require
from mesh_gate import approved
from packaged import packages,candidate,cfg,make,mj
from hashlib import sha256
from itertools import product
import csv,json,sys,math

def check(sku,record=False):
 audit=approved(sku)
 path=root/sku/'trials'
 data=read(path/'map.json');cases=data['cases']
 require(data['engine']==mj.__version__ and data['spec']==packages[sku],'Engine or package mismatch')
 require(data['sites']==list(candidate(sku)),'Unexpected targets')
 with (path/'results.csv').open() as f:rows=list(csv.DictReader(f))
 keys=list(product(cfg,range(10),[.15,.35,.65],[-10,0,10]))
 require(len(rows)==len(cases)==len(keys)==270,'Incomplete paired sweep')
 for i,(hand,r,mu,offset) in enumerate(keys):
  c=cases[i]
  require((c['id'],c['hand'],c['site'],c['mu'],c['offset'])==(i,hand,r,mu,offset),'Wrong trial order')
  require(rows[i]=={k:str(v) for k,v in c.items() if k!='second'},'CSV mismatch')
  b=c['second']
  for run in [c,b]:
   require(all(math.isfinite(run[k]) for k in ('overlap','lift','force','rate','error','gap','speed','upright')),'Nonfinite')
   if run['status']=='placed':
    require(run['released'] and run['upright']>.97 and run['held']>=145 and run['overlap']<2 and run['speed']<.1 and run['error']<=25 and abs(run['gap'])<.005 and not run['blocked'],'Invalid placement')
  flag='Joint speed above limit' if max(c['rate'],b['rate'])>1 else 'Timestep disagreement' if c['status']!=b['status'] else ''
  require(flag==c['flag'] and c['decision']==('review' if flag else c['status']),'Invalid outcome')
  require(c['lifted']==(c['decision'] not in ('overlap','miss','blocked','review') and min(c['lift'],b['lift'])>=20),'Invalid lift')
  m,_=make(sku,hand,c['side'])
  frames=read(path/f'{i}.json')
  require(len(frames)==105,'Missing frames')
  for links,poses,contacts,force in frames:
   require(len(links)==m.body('item').id-1 and len(poses)==(1 if sku=='p046' else 2) and 0<=force<=c['force'],'Replay topology or force mismatch')
   require(all(len(p)==7 and abs(sum(v*v for v in p[3:])-1)<1e-4 for p in poses),'Invalid rotation')
 files=[path/'map.json',path/'results.csv',root/'hands.json',root/'generator/beef-profile.json',root/'generator/run.py',root/'generator/bag_tools.py']
 files.extend(path/f'{i}.json' for i in range(270))
 hashes={str(p.relative_to(root)):sha256(p.read_bytes()).hexdigest() for p in files}
 hashes['meshReview']=audit['signature']
 if record:(path/'provenance.json').write_text(json.dumps(hashes,indent=1)+'\n')
 require(read(path/'provenance.json')==hashes,'Stale package release')
 print(sku,'270 cases verified',flush=True)
if __name__=='__main__':
 for sku in packages:check(sku,'--record' in sys.argv)
