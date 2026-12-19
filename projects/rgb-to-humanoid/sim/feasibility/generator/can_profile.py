"""Photo-informed dimensions in metres. Top seam and foot are estimates."""
import numpy as np
import xml.etree.ElementTree as E
def compound(c,r,h,mass,name):
    # Hold cylinder inertia constant to isolate changes in contact geometry.
    u=mass*(3*r*r+h*h)/12
    E.SubElement(c,'inertial',pos='0 0 0',mass=str(mass),diaginertia=f'{u} {u} {mass*r*r/2}')
    props=dict(mass='0',friction='.35 .0005 .0001',solref='.004 1',condim='4',contype='1',conaffinity='7')
    E.SubElement(c,'geom',name=name,type='cylinder',size=f'.03135 {h/2-.0012}',**props)
    E.SubElement(c,'geom',type='cylinder',size='.0298 .0006',pos=f'0 0 {-.5*h+.0006}',**props)
    # Rounded annulus leaves the center open for nesting.
    a=np.linspace(0,2*np.pi,33)
    p=np.c_[(r-.001)*np.cos(a),(r-.001)*np.sin(a),a*0+h/2-.001]
    for v,w in zip(p,p[1:]):
        E.SubElement(c,'geom',type='capsule',size='.001',fromto=' '.join(map(str,np.r_[v,w])),**props)
