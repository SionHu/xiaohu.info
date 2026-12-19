"""Canonical object-frame approaches. Run from generator with the release environment."""
from orientation import (np,mj,Rotation,json,os,sys,subprocess,ProcessPoolExecutor,itertools,
                         attempt,model,out,dest,approved,save,hands,patch,digest)
from primitives import cached
from pathlib import Path
from contextlib import redirect_stdout

directions={'Top':[0,0,1],'Front':[0,-1,0],'Back':[0,1,0],'Left':[-1,0,0],'Right':[1,0,0],
            'Top-front':[0,-1,1],'Top-back':[0,1,1],'Top-left':[-1,0,1],'Top-right':[1,0,1],'Bottom':[0,0,-1]}
twists=[-90,-45,0,45,90]
mus=[.15,.35,.65]
offsets=[-10,0,10]
sites={'p123':0,'p062':1,'beef-profile':1,'p010':1,'p046':1}
folder=dest.parent/'canonical'

def pose(sku,n,direction,twist):
    d=np.array(directions[direction],float);d/=np.linalg.norm(d)
    z=np.array([0,0,1])
    axis=np.cross(z,d)
    align=Rotation.from_euler('x',180,degrees=True) if d[2]==-1 else Rotation.from_quat(np.r_[axis,1+d[2]])
    turn=Rotation.from_rotvec(d*np.deg2rad(twist))*align
    assert np.allclose(turn.apply(z),d)
    # All reference fits use a top approach. Keep the grip center and closure fixed.
    length=.07 if sku=='beef-profile' else .11 if sku in ('p123','p062') else .155
    seed=json.load(open(dest/(sku+'-paths.json')))[n][sites[sku]]
    assert seed['site']['side']==0
    seed['entry']=(length*(d-z)).tolist()
    return seed,tuple(turn.as_euler('xyz',degrees=True))

class Obstructed(Exception):pass

def task(job):
    sku,n,direction,twist=job
    seed,angle=pose(*job)
    forward=mj.mj_forward
    result=[]
    initial=[]
    def inspect(m,data):
        forward(m,data)
        if data.time!=0 or not np.any(m.geom_contype==4):return
        if mu==.35 and off==0:
            pads=[j for j in range(m.nbody) if m.body(j).name.startswith('pad_')]
            item=min(m.flex_vertbodyid) if m.nflex else m.body('item').id
            ids=[j for j in range(1,item) if j not in pads and m.body(j).name!='base']
            poseof=lambda idx:np.c_[data.xpos[idx],data.xquat[idx]].round(6).tolist()
            shape=data.flexvert_xpos.round(6).tolist() if m.nflex else poseof(list(range(item,m.nbody)))
            initial.append([poseof(ids),shape,[],0,poseof(pads)])
        # Reject starts below the support plane even when fully through the deck.
        if np.any(data.geom_xpos[m.geom_contype==2,2]<0):raise Obstructed('deck')
        for c in data.contact:
            if c.dist>=-.0001:continue
            tags=[int(m.geom_contype[g]) if g>=0 else 1 for g in c.geom]
            raise Obstructed('deck' if 4 in tags else 'self' if tags==[2,2] else 'object')
    # Construct the model outside the initial-state guard.
    if any(angle):model(sku,n,0,angle)
    with open(os.devnull,'w') as null,redirect_stdout(null):
        for mu,off in itertools.product(mus,offsets):
            try:
                with patch.object(mj,'mj_forward',inspect):
                    row=attempt(('canonical',n,sites[sku],mu,off),seed,angle)
                row.pop('site');row.pop('hand')
            except Obstructed as e:
                row=dict(mu=mu,offset=off,decision='obstructed',reason=str(e),runs=[])
                if mu==.35 and off==0:row['frame']=initial[-1]
            finally:cached.cache_clear()
            result.append(row)
    return dict(hand=n,direction=direction,twist=twist,entry=seed['entry'],cases=result)

def sweep(sku):
    os.environ.update(TRIAL_SKU=sku,BAG=sku,BAG_NEW='1',P062_PILLOW='1')
    mesh=approved(sku)['signature']
    jobs=list(itertools.product([sku],hands,directions,twists))
    folder.mkdir(exist_ok=True)
    cache=Path(os.environ['CANON_CACHE'])/sku if 'CANON_CACHE' in os.environ else None
    if cache:cache.mkdir(parents=True,exist_ok=True)
    files=[Path(__file__),Path('orientation.py'),Path('strategy_sweep.py'),dest/(sku+'-paths.json'),out/'manifest.json',out/'web/manifest.json']
    import hashlib
    signature=hashlib.sha256(b''.join(p.read_bytes() for p in files)).hexdigest()
    paths=[cache/(signature+'-'+str(i)+'.json') if cache else None for i in range(len(jobs))]
    rows=[json.load(open(p)) if p and p.exists() else None for p in paths]
    with ProcessPoolExecutor(7) as pool:
        from concurrent.futures import as_completed
        work={pool.submit(task,j):i for i,j in enumerate(jobs) if rows[i] is None}
        for f in as_completed(work):
            i=work[f];rows[i]=f.result()
            if cache:save(paths[i],rows[i])
            print(sku,sum(r is not None for r in rows),*jobs[i][1:],flush=True)
    save(folder/(sku+'.json'),dict(sku=sku,mesh=mesh,engine=mj.__version__,source=signature,
        site=json.load(open(out/'sites.json'))[sku][sites[sku]],rows=rows))

if __name__=='__main__':
    if len(sys.argv)>1:sweep(sys.argv[1])
    else:
        for sku in sites:subprocess.run([sys.executable,__file__,sku],check=True)
