"""Rebuild each start pose, audit all paired decisions and export the canonical grid."""
from canonical import *
from collections import Counter
import csv,hashlib,io

def fingerprint(sku):
    files=[Path('canonical.py'),Path('orientation.py'),Path('strategy_sweep.py'),dest/(sku+'-paths.json'),out/'manifest.json',out/'web/manifest.json']
    return hashlib.sha256(b''.join(p.read_bytes() for p in files)).hexdigest()

def preflight(job):
    sku,n,direction,twist=job
    seed,angle=pose(*job)
    axis=np.array(directions[direction],float)
    axis/=np.linalg.norm(axis)
    turn=Rotation.from_euler('xyz',angle,degrees=True)
    assert np.allclose(turn.apply([0,0,1]),axis)
    zero=Rotation.from_euler('xyz',pose(sku,n,direction,0)[1],degrees=True)
    assert np.allclose((turn*zero.inv()).as_rotvec(),axis*np.deg2rad(twist))
    t=seed['site']
    p=json.load(open(out/'web'/f'{sku}-{n}-0.json'))
    (m,rot),shift=model(sku,n,0,angle)
    initial=p['plans'][int(sku=='p010' and t['z']==233)]
    v=np.array(seed['shift'])
    if sku=='beef-profile' and n!='dex1':v=np.array([v[1],-v[0],v[2]])
    v+=seed['entry'];v+=shift
    d=mj.MjData(m);d.qpos[:]=initial['q']
    d.qpos[:len(seed['initial'])]=seed['initial']
    width=len(seed['open'])+3
    for j in range(0,m.nu,width):
        d.qpos[p['adr'][j:j+3]]=np.array(initial['keys'][0][j:j+3])+[t['x']*.001,0,(t['z']-initial['z'])*.001]+v*([-1,1,1] if j else [1,1,1])
    result={}
    for off in offsets:
        d.qpos[p['off']]=off*.001
        mj.mj_forward(m,d)
        reasons=set()
        if np.any(d.geom_xpos[m.geom_contype==2,2]<0):reasons.add('deck')
        for c in d.contact:
            if c.dist<-.0001:
                tags=[int(m.geom_contype[g]) if g>=0 else 1 for g in c.geom]
                reasons.add('deck' if 4 in tags else 'self' if tags==[2,2] else 'object')
        result[off]=reasons
    return result

def verify(sku,buf,precheck=True):
    path=folder/(sku+'.json')
    data=json.load(open(path))
    site=json.load(open(out/'sites.json'))[sku][sites[sku]]
    assert data['mesh']==approved(sku)['signature'] and data['site']==site and data['engine']==mj.__version__
    assert data['source']==fingerprint(sku) and data['sku']==sku
    summary=Counter()
    for row,job in zip(data['rows'],itertools.product([sku],hands,directions,twists),strict=True):
        _,n,direction,twist=job
        assert (row['hand'],row['direction'],row['twist'])==job[1:]
        seed,_=pose(*job)
        assert np.allclose(row['entry'],seed['entry'])
        checks=preflight(job) if precheck else None
        for c,(mu,off) in zip(row['cases'],itertools.product(mus,offsets),strict=True):
            assert (mu,off)==(c['mu'],c['offset'])
            label=c['decision']
            if checks is not None:assert bool(checks[off])==(label=='obstructed'),(job,off,checks[off],label)
            if label=='obstructed':
                assert c['runs']==[] and c['reason'] in ('deck','object','self')
                if checks is not None:assert c['reason'] in checks[off]
            else:
                a,b=c['runs']
                for r in [a,b]:
                    assert np.isfinite([r['lift'],r['held'],r['error'],r['rate']]).all()
                    if sku in ('p123','p062'):assert np.isfinite(r['volume'])
                    if r['status']=='stack':
                        assert sku=='beef-profile' and r['error']<=8 and r['held']>=130 and not r['deck'] and r['penetration']<=2
                    if r['status']=='placed':
                        assert sku!='beef-profile' and r['error']<=25 and r['held']>=145 and r['overlap']<=2
                        if sku in ('p123','p062'):assert r['settleSpeed']<=.1 and r['finalHeight']>=240
                        else:assert r['released'] and not r['blocked'] and r['speed']<.1 and r['upright']>.97 and abs(r['gap'])<.005
                reason=('Flex inversion' if min(a.get('volume',1),b.get('volume',1))<=0 else 'Joint speed' if max(a['rate'],b['rate'])>1 else 'Timestep disagreement' if a['status']!=b['status'] else 'Bilateral contact' if sku=='p123' and a['status']=='placed' and min(a['bilateral'],b['bilateral'])<145 else '')
                assert c['reason']==reason and label==('review' if reason else a['status'])
            if mu==.35 and off==0:
                frame=c['frame']
                assert frame[0] and frame[1] and np.isfinite(np.array(frame[0])).all() and frame[3]>=0
            summary[label]+=1
            values=[v for r in c['runs'] for v in (r['status'],r['held'],r['lift'],r['error'],r['rate'],r.get('penetration',r.get('overlap')))]
            buf.writerow(['P118' if sku=='beef-profile' else sku.upper(),n,site['name'],direction,twist,mu,off,label,c['reason']]+(values or ['']*12))
    print(sku,summary,flush=True)

if __name__=='__main__':
    assert __debug__
    if '--preflight' in sys.argv:
        for sku in sites:
            counts=Counter()
            for j in itertools.product([sku],hands,directions,twists):
                for r in preflight(j).values():counts[','.join(sorted(r)) or 'clear']+=3
            print(sku,counts,flush=True)
        sys.exit()
    buf=io.StringIO()
    w=csv.writer(buf,lineterminator='\n')
    w.writerow(['sku','hand','target','direction','twist_deg','mu','offset_mm','decision','reason']+[k+'_'+dt for dt in ('1ms','0.5ms') for k in ('outcome','held','lift_mm','error_mm','speed_ratio','penetration_mm')])
    for sku in sites:verify(sku,w)
    f=folder/'trials.csv'
    if '--record' in sys.argv:f.write_text(buf.getvalue())
    assert buf.getvalue()==f.read_text()
    files=[folder/(sku+'.json') for sku in sites]+[f]
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    if '--record' in sys.argv:save(folder/'manifest.json',hashes)
    assert hashes==json.load(open(folder/'manifest.json'))
