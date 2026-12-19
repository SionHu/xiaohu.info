"""Compute plans once from nominal geometry. No measured contacts or rollout outcomes."""
from hand_fit import *
from scipy.optimize import least_squares
from primitives import out,hands
from bag_tools import shoes
dest=out.parent/'strategies'
def target(sku,t,n):
 # Half-depth of the nominal collision cross section along the opposition axis.
 x=abs(t['x']);z=t['z'];sep=57 if n=='dex1' else 52
 if sku=='p123':
  x=sep
  h=np.interp(z,[4,66,128,190,252,314],[50,54,53,49,34,10])*(1-.30*(sep/np.interp(z,[4,66,128,190,252,314],[94,98,98,96,94,90]))**2)
 elif sku=='p062':
  h=np.interp(z,[4,44,108,172.6,237.2,301.2,341.2],[9,24,34,35,34,24,9])*(1-.38*(x/80)**2)
 elif sku=='p010':h=10 if z==233 else np.sqrt(48**2-x**2)
 elif sku=='p046':h=39.5
 else:h=33.02
 return h*.001

def fit(sku,t,n,prior):
 m,r,adr,anchors,fk=kinematics(n)
 initial=cfg[n];lo,hi=m.jnt_range[adr].T
 close=np.array(initial['close']);h=target(sku,t,n)
 # Use the actual commanded closure as the neutral regularizer.
 web=json.load(open(out/'web'/f"{sku}-{n}-{t['side']}.json"))
 keys=web['plans'][int(sku=='p010' and t['z']==233)]['keys']
 neutral=np.clip(keys[2][3:3+len(lo)],lo,hi)
 unit=.022 if n=='dex1' else .55
 if sku=='p062':
  # Passive pads are fitted in bag_tools.mount at 65% closure. Use the inward face.
  q=.35*np.array(initial['open'])+.65*close
  d=mj.MjData(m);d.qpos[:3]=-r.apply(initial['center']);d.qpos[adr]=q
  init_mimic(n,d,['']);mj.mj_kinematics(m,d)
  pad={i:np.array([x,y-3*np.sign(y),z])*.001 for i,x,y,z,*_ in shoes[n]}
  patch=np.array([(pad[i]-d.xpos[i])@d.xmat[i].reshape(3,3) for i in tips[n]])
  def points(q):
   d.qpos[adr]=q;init_mimic(n,d,['']);mj.mj_kinematics(m,d)
   return d.xpos[tips[n]]+np.einsum('ijk,ik->ij',d.xmat[tips[n]].reshape(-1,3,3),patch)
 else:points=fk
 x=points(close)[:,0]
 half=np.full(len(x),h)
 if sku=='beef-profile':
  half=np.sqrt(np.maximum(h*h-x*x,.012**2))
  x=np.clip(x,-h*.91,h*.91)
 sign=np.ones(len(x));sign[0]=-1
 # Setpoint preload, applied through the same saturated servos as fixed.
 squeeze=.005 if n=='dex1' else .007
 targetp=np.stack([x,sign*np.maximum(.001,half-squeeze),np.zeros(len(x))],axis=1)
 weight=np.ones(len(x));weight[0]=np.sqrt(len(x)-1)
 if n=='brainco' and sku=='beef-profile':weight[-1]=.25
 def cost(v):
  q=v[3:];error=(points(q)+v[:3]-targetp)*[55,185,90]
  residual=[(error*weight[:,None]).ravel(),v[:3]*[85,60,65],.36*(q-neutral)/unit]
  if prior is not None:residual.append(.85*(q-prior)/unit)
  return np.concatenate(residual)
 bound=np.array([.009,.012,.012])
 if sku=='p123':bound[0]=.002
 start=neutral if prior is None else .65*neutral+.35*prior
 res=least_squares(cost,np.r_[np.zeros(3),start],bounds=(np.r_[-bound,lo],np.r_[bound,hi]),max_nfev=100)
 q=res.x[3:];offset=res.x[:3]
 assert res.success and np.isfinite(res.x).all()
 return dict(close=q.tolist(),shift=offset.tolist(),target=targetp.tolist(),fitted=(points(q)+offset).tolist(),open=keys[0][3:3+len(q)])
if __name__=='__main__':
 human=json.load(open(dest/'priors.json'))
 for sku,sites in json.load(open(out/'sites.json')).items():
  if len(sys.argv)>1 and sku not in sys.argv[1:]:continue
  plans={}
  for method in ['contact','huro']:
   plans[method]={n:[fit(sku,t,n,None if method=='contact' else np.mean(human[sku][n],axis=0)) for t in sites] for n in hands}
  (dest/(sku+'-plans.json')).write_text(json.dumps(plans,allow_nan=False,separators=(',',':')))
