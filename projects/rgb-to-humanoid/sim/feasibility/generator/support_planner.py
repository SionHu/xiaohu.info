"""Offline HuRo refinement. Screen full hand paths, then measure contact support
at a planning friction outside the scored grid. No changes during evaluation."""
from strategy_sweep import one, dest, out, hands
from bag_tools import init_mimic
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
import numpy as np, mujoco as mj, json, os, sys, subprocess

def plan_site(job,directional=False):
    n,i=job
    sku=os.environ['TRIAL_SKU']
    t=json.load(open(out/'sites.json'))[sku][i]
    raw=json.load(open(dest/(sku+'-plans.json')))['contact' if directional else 'huro'][n][i]
    if 'screen' in raw:raise ValueError('Regenerate seeds with contact_plans.py before screening again')
    human=None if directional else np.array(json.load(open(dest/'priors.json'))[sku][n])
    p=json.load(open(out/'web'/f"{sku}-{n}-{t['side']}.json"))
    ref=p['plans'][int(sku=='p010' and t['z']==233)]
    model=mj.MjModel.from_xml_string(p['xml'])
    d=mj.MjData(model)
    dual=sku=='p123'
    width=model.nu//(2 if dual else 1)
    lo,hi=np.array(p['limits'][:width-3]).T
    base=np.array(raw['open'])
    neutral=np.clip(ref['keys'][2][3:width],lo,hi)
    seed=np.array(raw['close'])
    shift=np.array(raw['shift'])
    unit=hi-lo
    # Reward retention of the demonstrated finger configuration through transfer.
    goal=neutral if directional else human[1]
    entry=np.zeros(3)
    def path(op,v):
        x,y,z=v
        s=t['side']
        delta=np.array([y,-x,z] if sku=='beef-profile' and n!='dex1' else [s*z,y,-s*x] if s else v)
        keys=np.array(ref['keys'][:2])
        for j in range(0,model.nu,width):
            keys[:,j:j+3]+=delta*([-1,1,1] if j else [1,1,1])+np.array([t['x'],0,t['z']-ref['z']])*.001
            keys[0,j:j+3]+=entry*([-1,1,1] if j else [1,1,1])
            keys[:,j+3:j+width]=op
        d.qpos[:]=ref['q']
        loss=0
        for a in np.linspace(0,1,13):
            d.qpos[p['adr']]=(1-a)*keys[0]+a*keys[1]
            init_mimic(n,d,['','L_'] if dual else [''])
            mj.mj_forward(model,d)
            if not a and np.any(d.contact.dist<-.0001):return np.inf
            for c in d.contact:
                if any(g>=0 and model.geom_contype[g]==2 for g in c.geom):
                    loss+=max(0,-1000*c.dist)**2
        return loss
    def preshape(v):
        # Bound each actuator independently. Mimic joints follow their URDF parent.
        target=base if directional else np.clip(base+.11*(human[0]-base),lo,hi)
        def cost(q):
            return path(q,v)+.1*np.sum(((q-target)/unit)**2)
        q=min([base,target],key=cost).copy()
        for j in range(len(q)):
            choices=[q.copy() for _ in range(5)]
            for u,k in zip(choices,[0,-.18,.18,-.08,.08]):
                u[j]=np.clip(q[j]+unit[j]*k,lo[j],hi[j])
            q=min(choices,key=cost)
        return q
    def evaluate(op,cl,v):
        loss=path(op,v)
        if not np.isfinite(loss):return None
        candidate=dict(raw,open=op.tolist(),close=cl.tolist(),shift=v.tolist())
        if directional:candidate['entry']=entry.tolist()
        candidate.pop('fitted',None)
        metrics=[]
        step=mj.mj_step
        def watch(m,data,**kw):
            step(m,data,**kw)
            if data.time<ref['times'][3] or data.time>=ref['times'][4] or round(data.time*1000)%10:return
            up=0.;links=set();f=np.zeros(6)
            for j,c in enumerate(data.contact):
                for k,g in enumerate(c.geom):
                    if g<0 or m.geom_contype[g]!=2:continue
                    other=c.geom[1-k]
                    if not (c.flex[1-k]>=0 or (other>=0 and m.geom_bodyid[other]>=(m.nbody-1 if sku=='beef-profile' else p['item']))):continue
                    mj.mj_contactForce(m,data,j,f)
                    up+=(1 if k==0 else -1)*(c.frame.reshape(3,3).T@f[:3])[2]
                    if f[0]>.01:links.add(m.geom_bodyid[g])
            mass=m.body_mass[m.flex_vertbodyid].sum() if m.nflex else m.body_subtreemass[m.nbody-1 if sku=='beef-profile' else p['item']]
            q=data.qpos[np.array(p['adr'][3:width])]
            metrics.append([np.clip(up/(9.81*mass),-1,1),len(links)>=2,np.mean(abs(q-goal)/unit)])
        # Use the unchanged paired runner for all candidates, including safety gates.
        with patch.object(mj,'mj_step',watch):
            row=one(('directional' if directional else 'huro',n,i,.48,0),candidate)
        support,contact,pose=np.mean(metrics,axis=0)
        a,b=row['runs']
        score=(12*(row['decision'] in ('placed','stack'))+3*support+2*contact
               +min(a['held'],b['held'])/80-(0 if directional else 1.5*pose)-.002*min(loss,2000)
               -4*int(row['decision']=='review')-3*int(a.get('blocked',False)))
        return dict(candidate,screen=dict(score=float(score),support=float(support),contact=float(contact),
                poseError=float(pose),pathCost=float(loss),decision=row['decision'],mu=.48))
    pool=[]
    if directional:
        from directional import entries
        for name,entry in entries(sku,t):
            for fit,v,cl in [('contact',shift,seed),('neutral blend',.25*shift,.9*neutral+.1*seed)]:
                op=base if fit=='contact' else preshape(v)
                result=evaluate(op,cl,v)
                if not result:raise ValueError((sku,n,i,name,fit,'initial overlap'))
                pool.append(dict(result,direction=name,fit=fit))
    else:
        for v,cl in [(shift,seed),(shift,np.clip(seed+.35*(neutral-seed)+.08*(goal-seed),lo,hi)),
                     (.25*shift,.9*neutral+.1*seed),(shift*[1,1,0]+[0,0,.011],np.clip(seed+.15*(seed-base),lo,hi))]:
            op=base if not pool else preshape(v)
            result=evaluate(op,cl,v)
            if result:pool.append(result)
    best=max(pool,key=lambda a:a['screen']['score'])
    best['screen']['candidates']=len(pool)
    if directional:
        assert len(pool)==6
        best['probes']=[{k:r[k] for k in ['direction','fit','entry','open','close','shift','screen']} for r in pool]
    best['site']=t
    # Export exact mimic initialization for the browser.
    d.qpos[:]=ref['q']
    for j in range(0,model.nu,width):d.qpos[p['adr'][j+3:j+width]]=best['open']
    init_mimic(n,d,['','L_'] if dual else [''])
    best['initial']=d.qpos[:max(p['adr'])+2].tolist()
    return best

if __name__=='__main__':
    if len(sys.argv)==1:
        for sku in json.load(open(out/'sites.json')):
            subprocess.run([sys.executable,__file__,sku],check=True)
    else:
        sku=sys.argv[1]
        os.environ.update(TRIAL_SKU=sku,BAG=sku,BAG_NEW='1',P062_PILLOW='1')
        file=dest/(sku+'-plans.json')
        plans=json.load(open(file))
        with ProcessPoolExecutor(4) as pool:
            rows=list(pool.map(plan_site,[(n,i) for n in hands for i in range(3)]))
        plans['huro']={n:rows[j*3:j*3+3] for j,n in enumerate(hands)}
        file.write_text(json.dumps(plans,allow_nan=False,separators=(',',':')))
