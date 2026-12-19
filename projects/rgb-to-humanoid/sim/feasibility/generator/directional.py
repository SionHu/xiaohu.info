"""Equal budget search over three approach vectors and two distinct hand fits."""
from strategy_sweep import one, dest, out, hands, approved, digest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, mujoco as mj, json, os, sys, subprocess, itertools

def entries(sku,site):
    side=site['side']
    # Tilt the path, keeping its length, duration and endpoint unchanged.
    length=(.07 if sku=='beef-profile' else .11 if sku in ('p123','p062') else .145 if side else .155)
    axis=np.array([side,0,0] if side else [0,0,1])
    yield ('left' if side<0 else 'right' if side else 'top'),np.zeros(3)
    for sign in [-1,1]:
        if sku=='p123':
            # Both wrists move toward the midline, mirrored in X.
            tangent=np.array([.8,.6*sign,0])
            name='paired '+('front' if sign<0 else 'back')
        elif side:
            tangent=np.array([0,.6*sign,.8])
            name=('left' if side<0 else 'right')+' + '+('front' if sign<0 else 'back')
        else:
            tangent=np.array([sign,0,0])
            name='top + '+('left' if sign<0 else 'right')
        angle=np.deg2rad(30)
        yield name,length*((np.cos(angle)-1)*axis+np.sin(angle)*tangent)

def generate(pair):
    from support_planner import plan_site
    return plan_site(pair,directional=True)

def run(job):
    n,i,mu,off=job
    plan=json.load(open(dest/(os.environ['TRIAL_SKU']+'-paths.json')))[n][i]
    return one(('directional',n,i,mu,off),plan)

def save(path,obj):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,allow_nan=False,default=float,separators=(',',':')))
    tmp.replace(path)

def sweep(sku):
    os.environ.update(TRIAL_SKU=sku,BAG=sku,BAG_NEW='1',P062_PILLOW='1')
    mesh=approved(sku)['signature']
    sites=json.load(open(out/'sites.json'))[sku]
    path=dest/(sku+'-paths.json')
    with ProcessPoolExecutor(6) as workers:
        results=list(workers.map(generate,itertools.product(hands,range(3))))
        plans={n:results[k*3:k*3+3] for k,n in enumerate(hands)}
        save(path,plans)
        signature=digest(plans)
        rows=list(workers.map(run,itertools.product(hands,range(3),[.15,.35,.65],[-10,0,10])))
        assert digest(json.load(open(path)))==signature
        save(dest/(sku+'-directional.json'),dict(sku=sku,method='directional',mesh=mesh,
            engine=mj.__version__,sites=sites,planHash=signature,cases=rows))

if __name__=='__main__':
    if len(sys.argv)>1:sweep(sys.argv[1])
    else:
        for sku in json.load(open(out/'sites.json')):
            subprocess.run([sys.executable,__file__,sku],check=True)
