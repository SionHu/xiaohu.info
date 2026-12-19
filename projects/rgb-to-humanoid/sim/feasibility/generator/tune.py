from robust_plan import *
def compare(pool,shape):
 plans=json.load(open('../brainco-'+shape+'.json'))[:3]
 gains=[None,(.032,.025,.055),(.018,.012,.04),(.04,.016,.035),(.01,.03,.035),(.055,.04,.06),(.02,.015,.023)]
 cases=[(.17,-.2,.5,1),(.32,.4,-.4,1),(.39,-.6,-.25,1),(.59,.35,.3,1),(.32,.4,-.4,2),(.59,.35,.3,2)]
 if shape!='tray':cases+=[(.21,.15,-.2,2),(.45,-.35,-.22,2)]
 args=[(shape if shape=='tray' or i%2==0 else 'cylinder',p['plan'],*case,gain) for p in plans for gain in gains for i,case in enumerate(cases)]
 res=list(pool.map(evaluate,args))
 rows=[]
 for j,p in enumerate(plans):
  for gain in gains:
   tests=res[:len(cases)];res=res[len(cases):]
   rows.append(dict(plan=p['plan'],gain=gain,tests=tests))
   print(shape,j,gain,''.join('Y' if a[0] else '-' for a in tests),sum(bool(a[-1]) for a in tests),max(a[4] for a in tests),flush=True)
 Path('/tmp/'+shape+'-gains.json').write_text(json.dumps(rows))
if __name__=='__main__':
 with ProcessPoolExecutor(6) as pool:
  for s in ['tray','profile']:compare(pool,s)
