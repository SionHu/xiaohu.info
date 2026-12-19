"""Second-stage wrist pose search on frozen directional grasps, in world axes."""
import itertools,json,os,sys,subprocess
from functools import lru_cache
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
from xml.etree import ElementTree as ET
import numpy as np, mujoco as mj
from scipy.spatial.transform import Rotation
from directional import one, dest,out,hands,approved,digest,save

angles=[(0,0,0),(-12,0,0),(12,0,0),(0,-15,0),(0,15,0),(0,0,-20),(0,0,20)]
def choices(sku):
    # Shared paired-hand envelope. Larger inward pitch or yaw starts in self-collision.
    if sku=='p123':return angles[:3]+[(0,-5,0),(0,15,0),(0,0,-10),(0,0,10)]
    return angles
mirror=np.diag([-1,1,1])
centers={n:v['center'] for n,v in json.load(open('beef-profile.json'))['hands'].items()}
def vec(v):return ' '.join(str(float(x)) for x in v)

@lru_cache(12)
def model(sku,n,side,angle):
    p=json.load(open(out/'web'/f'{sku}-{n}-{side}.json'))
    root=ET.fromstring(p['xml'])
    turn=Rotation.from_euler('xyz',angle,degrees=True).as_matrix()
    for prefix in (['','L_'] if sku=='p123' else ['']):
        b=root.find(f"./worldbody/body[@name='{prefix}wrist']")
        old=Rotation.from_quat(np.roll(np.fromstring(b.get('quat'),sep=' '),-1))
        new=Rotation.from_matrix((mirror@turn@mirror if prefix else turn)@old.as_matrix())
        if not prefix:
            rot=new
            shift=old.apply(centers[n])-new.apply(centers[n])
        b.set('quat',vec(np.roll(new.as_quat(),1)))
        for j,axis in enumerate(new.as_matrix()):
            b.find(f"joint[@name='{prefix}a{j}']").set('axis',vec(axis))
    m=mj.MjModel.from_xml_string(ET.tostring(root,encoding='unicode'))
    if sku=='p062':
        from pillow import reinforce
        reinforce(m)
    assert [m.nq,m.nu,m.nbody,m.ngeom,m.nflexvert]==p['count']
    assert not m.nmocap and m.actuator_forcelimited.all()
    d=mj.MjData(m)
    mj.mj_forward(m,d)
    for prefix in (['','L_'] if sku=='p123' else ['']):
        ids=[m.joint(prefix+'a'+str(j)).id for j in range(3)]
        assert np.allclose(d.xaxis[ids],np.eye(3),atol=1e-10)
    return (m,rot),shift.tolist()

def attempt(job,seed,angle):
    _,n,i,mu,off=job
    if not any(angle):return one(job,seed)
    sku=os.environ['TRIAL_SKU']
    pair,_=model(sku,n,seed['site']['side'],angle)
    # Isolate each model by pose. Keep the original controller, transfer and scorer.
    if sku=='beef-profile':
        import run as module
        name='build'
    elif sku in ('p123','p062'):
        import bag_check as module
        name='make'
    else:
        import packaged as module
        name='make'
    with patch.object(module,name,lambda *a,**kw:pair):
        return one(job,seed)

def rank(decision,held,lift,error):
    return (12*int(decision in ('stack','placed')) + held/80 + min(1,max(0,lift)/105)
            -min(1,error/240)-4*int(decision=='review')-3*int(decision in ('blocked','overlap','collision')))

def probe(job):
    n,i,idx=job
    sku=os.environ['TRIAL_SKU']
    seed=json.load(open(dest/(sku+'-paths.json')))[n][i]
    angle=choices(sku)[idx]
    row=attempt(('orientation',n,i,.48,0),seed,angle)
    runs=row['runs']
    held=min(r['held'] for r in runs)
    lift=min(r['lift'] for r in runs)
    error=max(r['error'] for r in runs)
    return dict(angle=angle,decision=row['decision'],reason=row['reason'],held=held,lift=lift,error=error,
                score=rank(row['decision'],held,lift,error),mu=.48,offset=0,runs=runs)

def evaluate(job):
    _,n,i,mu,off=job
    seed=json.load(open(dest/(os.environ['TRIAL_SKU']+'-poses.json')))[n][i]
    return attempt(job,seed,tuple(seed['angle']))

def sweep(sku):
    os.environ.update(TRIAL_SKU=sku,BAG=sku,BAG_NEW='1',P062_PILLOW='1')
    mesh=approved(sku)['signature']
    sites=json.load(open(out/'sites.json'))[sku]
    path=dest/(sku+'-poses.json')
    plans=json.load(open(dest/(sku+'-paths.json')))
    with ProcessPoolExecutor(6) as pool:
        probes=iter(pool.map(probe,itertools.product(hands,range(3),range(len(angles)))))
        for n in hands:
            for plan in plans[n]:
                trials=list(itertools.islice(probes,len(angles)))
                best=max(trials,key=lambda r:r['score'])
                plan.pop('probes')
                plan.update(angle=best['angle'],orientations=trials)
        save(path,plans)
        signature=digest(plans)
        rows=list(pool.map(evaluate,itertools.product(['orientation'],hands,range(3),[.15,.35,.65],[-10,0,10])))
        assert digest(json.load(open(path)))==signature
        save(dest/(sku+'-orientation.json'),dict(sku=sku,method='orientation',mesh=mesh,
            engine=mj.__version__,sites=sites,planHash=signature,cases=rows))

if __name__=='__main__':
    if len(sys.argv)>1:sweep(sys.argv[1])
    else:
        for sku in json.load(open(out/'sites.json')):
            subprocess.run([sys.executable,__file__,sku],check=True)
