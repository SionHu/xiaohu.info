"""Calibrated top-down RGB capture before wrist entry. No depth or ID buffers."""
import cv2,numpy as np,mujoco as mj
W,H=480,320
Z=.52
F=H/(2*np.tan(np.deg2rad(36)/2))
def capture(offsets,r,h,tray=False):
    xml=f'''<mujoco><worldbody><camera name="overhead" pos=".09 0 {Z}" fovy="36"/>
    <light pos="-.25 -.35 .8" dir=".3 .4 -1"/>
    <geom type="box" pos=".09 0 -.012" size=".4 .25 .012" rgba=".48 .55 .61 1"/>
    <body><freejoint/><geom type="cylinder" size="{r} {h/2}" rgba=".82 .54 .18 1"/></body>
    <body><freejoint/><geom type="cylinder" size="{r} {h/2}" rgba=".82 .54 .18 1"/></body>
    </worldbody></mujoco>'''
    if tray:
        from tray import parts
        assets=[];geoms=[]
        for name,v in parts():
            assets.append(f'<mesh name="{name}" vertex="{" ".join(map(str,v.ravel()))}"/>')
            color=".04 .51 .84 1" if "rim" in name or "bridge" in name else ".25 .26 .28 1"
            geoms.append(f'<geom type="mesh" mesh="{name}" rgba="{color}"/>')
        xml=xml.replace('<worldbody>','<asset>'+''.join(assets)+'</asset><worldbody>').replace(f'<geom type="cylinder" size="{r} {h/2}" rgba=".82 .54 .18 1"/>',''.join(geoms))
    m=mj.MjModel.from_xml_string(xml);d=mj.MjData(m)
    out={}
    with mj.Renderer(m,height=H,width=W) as camera:
        for y in offsets:
            d.qpos[:3]=[0,y/1000,h/2];d.qpos[7:10]=[.18,0,h/2]
            mj.mj_forward(m,d);camera.update_scene(d,camera='overhead')
            out[y]=camera.render().copy()
    return out

def sensor(rgb,seed):
    rng=np.random.default_rng(seed)
    a=np.clip(cv2.GaussianBlur(rgb,(5,5),.85)*rng.uniform(.87,1.1)+rng.normal(0,4,rgb.shape),0,255).astype('uint8')
    return cv2.imdecode(cv2.imencode('.jpg',a[:,:,::-1],[cv2.IMWRITE_JPEG_QUALITY,85])[1],1)[:,:,::-1].copy()

def estimate(rgb,r,h,tray=False):
    scale=(Z-h)/F
    hsv=cv2.cvtColor(rgb,cv2.COLOR_RGB2HSV)
    if tray:
        from tray import W as width,L
        mask=cv2.inRange(hsv,(85,130,90),(125,255,255))
        mask=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
        mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8))
        hits=[]
        for c in cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]:
            (u,v),sides,_=cv2.minAreaRect(c)
            if np.allclose(np.sort(sides)*scale,[width,L],rtol=.1):
                hits.append([.09+(u-(W-1)/2)*scale,((H-1)/2-v)*scale])
        if len(hits)!=2:raise ValueError('Expected two intact blue trays')
        return np.array(sorted(hits))
    mask=cv2.inRange(hsv,(6,65,55),(35,255,255))
    blobs=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
    hits=[]
    for c in blobs:
        area=cv2.contourArea(c)
        if not .78<area/(np.pi*(r/scale)**2)<1.22:continue
        if 4*np.pi*area/cv2.arcLength(c,True)**2<.68:continue
        # The top face is circular. The outer silhouette also includes a
        # narrow strip of sidewall, which biases the center estimate.
        M=cv2.moments(c);u,v=M['m10']/area,M['m01']/area
        hits.append([.09+(u-(W-1)/2)*scale,((H-1)/2-v)*scale])
    if len(hits)!=2:raise ValueError('Expected two separate visible gold lids')
    return np.array(sorted(hits))
