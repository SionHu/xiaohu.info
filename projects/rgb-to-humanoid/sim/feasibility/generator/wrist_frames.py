"""Export wrist and slide transforms. Check pivot, mirror and unchanged model physics."""
from orientation import *
def frames():
    output={}
    for sku,sites in json.load(open(out/'sites.json')).items():
        seeds=json.load(open(dest/(sku+'-paths.json')))
        for n in hands:
            for side in sorted(set([0] if sku in ['p123','beef-profile'] else [-1,0,1])):
                key=f'{sku}-{n}-{side}'
                p=json.load(open(out/'web'/(key+'.json')))
                orig=mj.MjModel.from_xml_string(p['xml'])
                if sku=='p062':
                    from pillow import reinforce
                    reinforce(orig)
                q0=Rotation.from_quat(np.roll(orig.body('wrist').quat,-1))
                output[key]=[]
                for angle in choices(sku):
                    (m,r),shift=model(sku,n,side,angle)
                    for field in ['body_mass','body_inertia','geom_size','geom_pos','geom_friction','geom_contype','geom_conaffinity','geom_solref','geom_solimp','jnt_range','jnt_stiffness','dof_damping','actuator_forcerange','actuator_gainprm','mesh_vert','flex_stiffness','flex_elem','eq_type']:
                        assert np.array_equal(getattr(m,field),getattr(orig,field)),(key,field)
                    assert np.allclose(r.apply(centers[n])+shift,q0.apply(centers[n]))
                    transforms={}
                    for prefix in (['','L_'] if sku=='p123' else ['']):
                        b=m.body(prefix+'wrist')
                        transforms[prefix]=dict(quat=b.quat.tolist(),axes=[m.joint(prefix+'a'+str(j)).axis.tolist() for j in range(3)])
                        if prefix:assert np.allclose(Rotation.from_quat(np.roll(b.quat,-1)).as_matrix(),mirror@r.as_matrix()@mirror)
                    output[key].append(dict(angle=angle,shift=shift,transforms=transforms))
                    # Test all reference starts with the same free-object offsets as the grid.
                    for i,t in enumerate(sites):
                        if t['side']!=side:continue
                        a=seeds[n][i]
                        conf=p['plans'][int(sku=='p010' and t['z']==233)]
                        v=np.array(a['shift'])
                        if sku=='beef-profile' and n!='dex1':v=np.array([v[1],-v[0],v[2]])
                        else:v=Rotation.from_euler('y',90*side,degrees=True).apply(v)
                        v+=a['entry'];v+=shift
                        d=mj.MjData(m);d.qpos[:]=conf['q']
                        d.qpos[:len(a['initial'])]=a['initial']
                        width=len(a['open'])+3
                        for j in range(0,m.nu,width):
                            d.qpos[p['adr'][j:j+3]]=np.array(conf['keys'][0][j:j+3])+[t['x']*.001,0,(t['z']-conf['z'])*.001]+v*([-1,1,1] if j else [1,1,1])
                        for off in [-.01,0,.01]:
                            d.qpos[p['off']]=off
                            mj.mj_forward(m,d)
                            assert not np.any(d.contact.dist<-.0001),(key,i,angle,off,d.contact.dist.min())
    return output

if __name__=='__main__':
    data=frames()
    file=dest/'wrists.json'
    if '--record' in sys.argv:save(file,data)
    published=json.load(open(file))
    assert published.keys()==data.keys()
    for k,rows in data.items():
        for ref,row in zip(rows,published[k],strict=True):
            assert tuple(row['angle'])==ref['angle']
            assert np.allclose(row['shift'],ref['shift'],rtol=0,atol=1e-10)
            assert row['transforms'].keys()==ref['transforms'].keys()
            for prefix,t in ref['transforms'].items():
                saved=row['transforms'][prefix]
                assert np.allclose(t['axes'],saved['axes'],rtol=0,atol=1e-10)
                assert np.allclose(t['quat'],saved['quat'],rtol=0,atol=1e-10)
    print(len(data)*len(angles),'wrist frames verified')
