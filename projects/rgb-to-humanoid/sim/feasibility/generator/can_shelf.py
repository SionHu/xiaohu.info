"""Single-hand P118 shelf probe. Import under a stable module name for workers."""
import canonical as c, numpy as np, json
from functools import lru_cache
from xml.etree import ElementTree as ET
@lru_cache(10)
def fixture(h,a,gap,angle):
 base=json.load(open(c.out/'web'/f'beef-profile-{h}-0.json'))
 root=ET.fromstring(base['xml'])
 wrist=root.find("./worldbody/body[@name='wrist']")
 tip=c.Rotation.from_euler('x',0 if angle=='slide' else angle,degrees=True)
 rot=tip*c.Rotation.from_euler('xyz',a,degrees=True)*c.Rotation.from_quat(np.roll(np.fromstring(wrist.get('quat'),sep=' '),-1))
 vec=lambda v:' '.join(map(str,v))
 wrist.set('quat',vec(np.roll(rot.as_quat(),1)))
 for i,axis in enumerate(rot.as_matrix()):wrist.find(f"joint[@name='a{i}']").set('axis',vec(axis))
 ET.SubElement(root.find('worldbody'),'geom',name='ceiling',type='box',pos=vec([.09,.17,gap/1000+.01]),size='.6 .23 .01',contype='4',conaffinity='7')
 m=c.mj.MjModel.from_xml_string(ET.tostring(root,encoding='unicode'))
 if angle=='slide':return m,rot,[0,-.12,-.07]
 return m,rot,tip.apply([0,0,.12] if angle else [0,0,.07])-[0,0,.07]
def probe(job):
 from p118 import trial
 h,gap,angle,p=job
 return [*job,[trial((h,p,95.25,.35,0,s),(gap,angle)) for s in (1,2)]]
if __name__=='__main__':
 chosen=json.load(open(c.folder/'can-results.json'))['chosen']
 jobs=[(h,gap,angle,p) for h in c.hands for gap in [160,220,300,380] for angle in [0,45,90,'slide'] for p in ([chosen[h]] if not angle else [chosen[h]]+[[yaw,0,0,z,1,1,0] for yaw in range(-180,180,45) for z in [0,8]])]
 with c.ProcessPoolExecutor(6) as pool:c.save(c.folder/'can-shelf.json',list(pool.map(probe,jobs)))
