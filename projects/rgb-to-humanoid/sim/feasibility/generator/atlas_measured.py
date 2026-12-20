"""Evaluate stock-hand poses against user-supplied measured scenarios. No defaults."""
from atlas_validation import run_case,read,c,json,ProcessPoolExecutor
import argparse,math
from pathlib import Path
def evaluate_file(path,output):
 data=json.loads(path.read_text())
 if not data.get('source') or not data.get('conditions'):raise ValueError('Supply measurement source and conditions')
 rows=data['conditions']
 jobs=[];meta=[]
 for h in c.hands:
  for plan in read(h,'trials'):
   for r in rows:
    values=[float(r[k]) for k in ('mass_g','friction','y_mm','pulse_N','x_mm','yaw_deg')]
    cap=float(r['normal_limit_N'])
    if not all(map(math.isfinite,values+[cap])) or min(values[:2]+[cap])<=0:
     raise ValueError('Require finite inputs and positive mass, friction and total load limit')
    meta.append((h,plan['key'],r,cap))
    jobs.extend((h,plan['pose'],values,s) for s in [1,2])
 with ProcessPoolExecutor(4) as pool:
  it=iter(pool.map(run_case,jobs))
  results=[]
  for h,key,r,cap in meta:
   pair=[next(it),next(it)]
   safe=all(a['reason']=='held' and a['peak']<=cap for a in pair)
   results.append(dict(hand=h,key=key,condition=r,within_limit=safe,pair=pair))
 with output.open('x') as f:json.dump(dict(source=data['source'],results=results),f,allow_nan=False)
if __name__=='__main__':
 ap=argparse.ArgumentParser()
 ap.add_argument('input',type=Path)
 ap.add_argument('output',type=Path)
 args=ap.parse_args()
 evaluate_file(args.input,args.output)
