"""Deterministic elite search and matched controller ablation for one SKU."""
from stationary import c,seed,baseline,evaluate,fail,mj,np,json,dest
from flex_sweep import fingerprint
from concurrent.futures import ProcessPoolExecutor
import hashlib,sys,os,itertools
from pathlib import Path
from copy import deepcopy
root=dest/'stationary'
screen=[(.6,3)]
tune=[(.40,-6),(.40,6),(.58,-6),(.58,6)]
grid=list(itertools.product(c.mus,c.offsets))
extra=list(itertools.product([.23,.49],[-7,7]))
controls=[dict(threshold=t,brake=b,recover=r) for t,b,r in [(1,.25,180),(1,.55,240),(1,.8,320),(6,.50,220),(12,.75,300)]]
def source():
 files=['stationary.py','optimize_p123.py','refit.py','bag_tools.py','run.py']
 return c.digest([fingerprint('p123'),mj.__version__]+[hashlib.sha256(f.read_bytes()).hexdigest() for f in [*(Path(k) for k in files),dest/'p123-selected.json',c.folder.parent/'hands.json']])
def proposals(h):
 group=[baseline(h),seed(h,2),seed(h,27)]
 for direction,angle in [('Top',0),('Right',-90),('Right',90),('Left',0),('Top-right',-90),('Top-right',0),('Top-front',45)]:
  for shift in [0,8,14]:
   p=seed(h,27 if shift else 0)
   p.update(direction=direction,twist=angle)
   p['shift'][0]+=shift*.001
   group.append(p)
 # Include the prior development fit at +12 mm, identically for all hands.
 group[2]['shift'][0]+=.012
 if group[0]==group[1]:group[1]=seed(h,6)
 return group
def refine(h,best,generation):
 rng=np.random.default_rng(4725+generation)
 scale=.55**generation
 op=np.array(c.pose('p123',h,'Top',0)[0]['open'])
 children=[]
 for i in range(12):
  p=deepcopy(best[i%len(best)])
  p['shift']=np.clip(np.array(p['shift'])+scale*rng.normal(size=3)*[.005,.005,.008],[-.012,-.018,-.018],[.03,.018,.032]).tolist()
  p['close']=(op+(np.array(p['close'])-op)*(1+scale*rng.normal()*.19)).tolist()
  p['twist']=float(np.clip(p['twist']+rng.normal()*scale*6,-100,100))
  children.append(p)
 return children
def utility(a):
 if 'blocked' in a or a['minJ']<=0:return -1000.
 return (500*(fail(a)=='held')+a['held']*.6+min(80,a['lift'])*.25+10*a['last']
   -80*max(0,a['speed']-1)-50*max(0,a['pen']-2)-10*a['speed']-3*a['pen']-100*a['deck'])
def rank(results):
 scores=[utility(r) for r in results]
 return (sum(fail(r)=='held' for r in results),min(scores)+np.mean(scores))
def elites(trials,n):
 selected=[]
 for a in sorted(trials,key=lambda a:rank(a['runs']),reverse=True):
  if len(selected)>=n:break
  if a['plan'] not in selected:selected.append(a['plan'])
 assert len(selected)==n
 return selected
def portfolio(trials):
 # Reserve the prior fit and at least three distinct directions. Compare
 # two more asymmetric translations of the prior fit under the same budget.
 plans=[trials[0]['plan']]
 ranked=sorted(trials,key=lambda a:rank(a['runs']),reverse=True)
 for p in elites(trials,4):
  if p not in plans:plans.append(p)
 for a in ranked:
  if len(plans)>=7:break
  if a['plan']['direction'] not in {p['direction'] for p in plans}:plans.append(a['plan'])
 for a in ranked:
  if len(plans)>=7:break
  if a['plan'] not in plans:plans.append(a['plan'])
 for sign in [-1,1]:
  p=deepcopy(plans[0])
  p['shift'][1]+=sign*.004
  plans.append(p)
 assert len(plans)==9
 return plans
def run_job(job):
 cache=Path(os.environ["P123_CACHE"])/os.environ["P123_KEY"]
 p,mu,off,sub,ctrl,record=job
 file=cache/(c.digest(job)+'.json')
 if file.exists():return json.load(open(file))
 a=evaluate(p,mu,off,sub,ctrl,record)
 tmp=file.with_suffix(f".{os.getpid()}.part")
 c.save(tmp,a)
 tmp.replace(file)
 return a
def fit(pool):
 hands=c.hands
 log={h:[] for h in hands}
 def batch(groups,conditions):
  jobs=[(p,mu,y,1,ctl,False) for p,ctl in groups for mu,y in conditions]
  runs=iter(pool.map(run_job,jobs))
  return [dict(plan=p,control=ctl,runs=[next(runs) for _ in conditions]) for p,ctl in groups]
 for g in range(3):
  groups=[(p,None) for h in hands for p in (proposals(h) if g==0 else refine(h,elites(log[h],4),g-1))]
  for r in batch(groups,screen):log[r['plan']['hand']].append(r)
  print('screen',g,[(h,sum(fail(a['runs'][0])=='held' for a in log[h])) for h in hands],flush=True)
 finalists=batch([(p,None) for h in hands for p in portfolio(log[h])],tune)
 poses={h:elites([a for a in finalists if a['plan']['hand']==h],1)[0] for h in hands}
 print('pose',[(h,p['direction'],p['twist']) for h,p in poses.items()],flush=True)
 feedback=batch([(poses[h],ctl) for h in hands for ctl in controls],tune)
 picked={h:max([r for r in feedback if r['plan']['hand']==h],key=lambda x:rank(x['runs']))['control'] for h in hands}
 search=dict(source=source(),screen=log,finalists=finalists,feedback=feedback,poses=poses,controllers=picked)
 c.save(root/'search.json',search)
 print('controller',picked,flush=True)
 return search
def experiments(search):
 return [(h,name,p,ctl) for h in c.hands for name,p,ctl in [('baseline',baseline(h),None),('pose',search['poses'][h],None),('feedback',search['poses'][h],search['controllers'][h]),('velocity',search['poses'][h],dict(search['controllers'][h],damping=.006))]]
def test(pool,search):
 groups=experiments(search)
 jobs=[(p,mu,y,sub,ctl,sub==1 and (mu,y) in grid) for h,name,p,ctl in groups for mu,y in grid+extra for sub in (1,2)]
 results=iter(pool.map(run_job,jobs))
 rows=[]
 for h,name,p,ctl in groups:
  cases=[]
  for mu,y in grid+extra:
   pair=[next(results),next(results)]
   if 'frames' in pair[0]:
    frames=pair[0].pop('frames')
    c.save(root/f'{h}-{name}-{len(cases)}.json',frames)
   cases.append(dict(mu=mu,offset=y,runs=pair,passed=all(fail(a)=='held' for a in pair)))
  rows.append(dict(hand=h,method=name,plan=p,control=ctl,cases=cases))
  print(h,name,sum(a['passed'] for a in cases[:9]),sum(a['passed'] for a in cases[9:]),flush=True)
 c.save(root/'results.json',dict(source=source(),engine=mj.__version__,rows=rows))
if __name__=='__main__':
 assert __debug__
 root.mkdir(exist_ok=True)
 os.environ['P123_KEY']=source()
 cache=Path(os.environ['P123_CACHE'])/source()
 cache.mkdir(exist_ok=True,parents=True)
 with ProcessPoolExecutor(int(os.getenv('P123_WORKERS','6'))) as pool:
  search=fit(pool)
  test(pool,search)
