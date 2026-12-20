"""Select from the 40 rerun probes per hand, without consulting the evaluation grid."""
from flex_refit import replay
from flex_sweep import *
from refit import score
def choose(probes,h):
 valid=[r for r in probes if r['hand']==h and r['cases'][0]['decision'] not in ('obstructed','review','overlap')]
 return max(valid,key=score)
if __name__=='__main__':
 s=sys.argv[1]
 os.environ.update(TRIAL_SKU=s,BAG=s,BAG_NEW='1',P062_PILLOW='1')
 report=json.load(open(dest/(s+'-refit.json')))
 picks=[choose(report['search'],h) for h in c.hands]
 with ProcessPoolExecutor(3) as pool:
  rows=list(pool.map(replay,[(s,'rows',r) for r in picks]))
 print(s,[(r['hand'],r['index'],sum(a['decision']=='placed' for a in r['cases'])) for r in rows],flush=True)
 c.save(dest/(s+'-selected.json'),dict(rows=rows,source=fingerprint(s),scale=scale))
