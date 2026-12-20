"""Audit the P118 pose comparison from the generator directory."""
from can_checks import *
def load(stem):
 return json.load(open(c.folder/('can-'+stem+'.json')))
def check(r):
 if r['reason']=='overlap':
  assert len(r)==1
  return
 assert np.isfinite([r[k] for k in ['rate','pen','held','peak','tilt','share','drop']]).all()
 assert 0<=r['held']<=140 and len(r['trace'])==5
 reason='collision' if r['pen']>=2 or r['deck'] else 'speed' if r['rate']>1 else 'lost' if r['held']<130 or not r['last'] else 'held'
 assert r['reason']==reason
def passed(a):
 return sum(x['reason']==y['reason']=='held' for x,y in zip(a[::2],a[1::2],strict=True))
if __name__=='__main__':
 assert __debug__
 c.approved(sku)
 s,d,other=map(load,['search','results','checks'])
 assert len(d['tests'])==324 and len(other)==540
 assert not set(screen+tune)&set(itertools.product(cfg['masses_g'],c.mus,c.offsets))
 for h in hands:
  rows=s['rows'][h]
  first=candidates(h)
  assert len(rows)==127 and [r['pose'] for r in rows]==first+refine(rows[:len(first)])
  plans=[rows[0]['pose']]
  for r in sorted(rows,key=rank,reverse=True):
   if r['pose'] not in plans:plans.append(r['pose'])
   if len(plans)==9:break
  final=s['final'][h]
  assert [r['pose'] for r in final]==plans
  for group,n in ((rows,3),(final,18)):
   for r in group:
    assert len(r['runs'])==n
    for a in r['runs']:check(a)
  p=d['chosen'][h]
  assert p==max(final,key=rank)['pose']==s['chosen'][h]
  frames=load(h)
  assert len(frames)==54 and all(len(f)==39 for f in frames)
  full=list(itertools.product(cfg['masses_g'],c.mus,c.offsets,[1,2]))
  extra=list(itertools.product([91,98],[.19,.41,.60],[-8,4,8],[1,2]))
  for pose in [prior['selected'][h],p]:
   trials=[x for x in d['tests'] if x[:2]==[h,pose]]
   assert [tuple(x[2:-1]) for x in trials]==full
   runs=[x[-1] for x in trials]
   for r in runs:check(r)
   if pose!=p:
    assert [r['reason'] for r in runs]==[r['reason'] for k,t,*_,r in prior['tests'] if k==h and t==pose]
   print(h,pose,passed(runs))
  for i,v in enumerate(variants(h,p)):
   trials=[x for x in other if x[:3]==[h,i,v]]
   assert [tuple(x[3:-1]) for x in trials]==(full if i in (1,2) else extra)
   for x in trials:check(x[-1])
   print(h,i,passed([x[-1] for x in trials]))
 shelf=load('shelf')
 assert len(shelf)==624
 for h in hands:
  for gap in (160,220,300,380):
   for angle in (0,45,90,'slide'):
    rows=[r for k,g,a,p,r in shelf if (k,g,a)==(h,gap,angle)]
    assert len(rows)==(17 if angle else 1)
    for pair in rows:
     assert len(pair)==2
     for r in pair:
      if r['reason'] not in ('deck','shelf'):check(r)
