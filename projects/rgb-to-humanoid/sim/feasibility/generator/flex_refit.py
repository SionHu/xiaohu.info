"""Replay the historical refit finalists and calibration probes without re-selection."""
from flex_sweep import *
from refit import candidate, root
def replay(job):
 s,stage,r=job
 h=r['hand']
 plan,angle,d,t=candidate(s,h,r['index'])
 assert (plan['shift'],plan['close'],d,t)==(r['shift'],r['close'],r['direction'],r['twist'])
 with patch.object(c,'pose',return_value=(plan,angle)),patch.object(c,'mus',c.mus if stage=='rows' else [.6]),patch.object(c,'offsets',c.offsets if stage=='rows' else [3]):
  row=run((s,h,d,t))
 return dict(row,index=r['index'],close=r['close'],shift=r['shift'])
def replay_sku(s):
 os.environ.update(TRIAL_SKU=s,BAG=s,BAG_NEW='1',P062_PILLOW='1')
 src=json.load(open(root/(s+'.json')))
 with ProcessPoolExecutor(3) as pool:
  for stage in ['search','rows']:
   src[stage]=list(pool.map(replay,[(s,stage,r) for r in src[stage]]))
   print(s,stage,sum(a['reason']=='Flex inversion' for r in src[stage] for a in r['cases']),flush=True)
 c.save(dest/(s+'-refit.json'),dict(src,source=fingerprint(s),scale=scale))
if __name__=='__main__':
 if len(sys.argv)>1:replay_sku(sys.argv[1])
 else:
  for s in ['p123','p062']:subprocess.run([sys.executable,__file__,s],check=True)
