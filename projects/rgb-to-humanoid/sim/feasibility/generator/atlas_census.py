"""Full finite-grid census. Resume interrupted batches from an external cache."""
from atlas import *
import hashlib
def group(job):
 h,rows=job
 output=[]
 for idx,row in rows:
  p=command(h,row)
  a=evaluate((h,p,nominal,1))
  pair=[a]
  if a['reason']=='held':pair.append(evaluate((h,p,nominal,2)))
  output.append([idx,pair])
 return output
def read(h,k):
 return json.load(open(root/(h+'-'+k+'.json')))
def existing(h,grid):
 lookup={tuple(r[:5]):i for i,r in enumerate(grid)}
 success=read(h,'library')
 cache={lookup[tuple(a['pose']['grid'])]:a['pair'] for a in read(h,'random')}
 for i,r in enumerate(read(h,'screen')[:384]):
  key=lookup[tuple(r['pose']['grid'])]
  pair=[r['run']]
  if str(i) in success['poses']:pair=success['poses'][str(i)]['pair']
  if str(i) in success['rejected']:pair.append(success['rejected'][str(i)])
  if key in cache:assert cache[key][0]['reason']==pair[0]['reason']
  cache[key]=pair
 return cache
def compact(r):
 if 'held' not in r:return [r['reason']]
 return [r['reason'],r['held'],r['last'],r['rate'],r['pen'],r['deck'],round(r['peak'],4),round(r['tilt'],3),round(r['travel'],3),None if r['slip'] is None else round(r['slip'],3)]
def census(h,pool):
 grid=read(h,'grid')
 cache=existing(h,grid)
 signature=hashlib.sha256(b''.join(Path(f).read_bytes() for f in ['p118.py','atlas.py','atlas_census.py','run.py','orientation.py','beef-profile.json',root/(h+'-grid.json'),c.out/'web'/f'{sku}-{h}-0.json',c.dest/(sku+'-paths.json')])+mj.__version__.encode()).hexdigest()
 folder=Path(os.environ.get('ATLAS_CACHE',Path.home()/'.cache'/'can-atlas'))/signature
 folder.mkdir(parents=True,exist_ok=True)
 todo=[(i,row) for i,row in enumerate(grid) if row[5]>=0 and i not in cache]
 jobs=[]
 for i in range(0,len(todo),12):
  block=todo[i:i+12]
  path=folder/(c.digest(block)+'.json')
  if path.exists():cache.update(json.load(open(path)))
  else:jobs.append((path,pool.submit(group,(h,block))))
 for i,(path,future) in enumerate(jobs):
  out=future.result()
  temp=path.with_suffix('.tmp')
  c.save(temp,out);temp.replace(path)
  cache.update(out)
  if i%50==0:print(h,i,len(jobs),len(cache),flush=True)
 assert len(cache)==sum(x[5]>=0 for x in grid)
 summary=[];library=[]
 for idx,pair in sorted(cache.items()):
  if len(pair)==2 and all(a['reason']=='held' for a in pair):
   library.append(dict(index=idx,pose=command(h,grid[idx]),pair=pair))
  summary.append([idx,*map(compact,pair)])
 c.save(root/(h+'-census.json'),summary)
 c.save(root/(h+'-holds.json'),library)
 print(h,len(summary),len(library),'complete',flush=True)
if __name__=='__main__':
 import time
 with ProcessPoolExecutor(int(os.getenv('ATLAS_WORKERS','7'))) as pool:
  for h in c.hands:
   while not all((root/(h+'-'+k+'.json')).exists() for k in ('random','library')):time.sleep(5)
   census(h,pool)
