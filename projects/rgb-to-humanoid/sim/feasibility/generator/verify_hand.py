"""Build renderer binding by body name. Check compiled limits and contact geometry."""
from run import *
from import_hands import digest
out={}
for n,spec in specs.items():
 m,_=build(n)
 links=[]
 for link in spec['links']:
  index=m.body(link['body']).id-1
  assert digest(sim/'meshes'/link['file'])==link['sha']
  parts=[i for i in range(m.ngeom) if m.geom_bodyid[i]==index+1 and m.geom_contype[i]==2 and m.mesh(m.geom_dataid[i]).name.startswith(link['name']+'_')]
  assert parts,link['name']
  links.append(dict(index=index,file=link['file'],pose=link['pose'],pieces=len(parts)))
 for name,s in spec['limits'].items():
  j=m.joint(name)
  assert np.allclose(j.range,[s['lower'],s['upper']])
  assert np.allclose(m.jnt_actfrcrange[j.id],[-s['effort'],s['effort']])
  if 'mimic' in s:
   k=list(m.eq_obj1id).index(j.id)
   assert m.eq_obj2id[k]==m.joint(s['mimic']['joint']).id and m.eq_data[k,1]==float(s['mimic']['multiplier'])
  else:
   a=list(m.actuator_trnid[:,0]).index(j.id)
   assert np.allclose(m.actuator_forcerange[a],[-s['effort'],s['effort']])
 assert len(set(l['index'] for l in links))==m.nbody-3
 out[n]=links
 print(n,len(links),'visuals',sum(x['pieces'] for x in links),'contact pieces')
(sim/'feasibility/visual-links.json').write_text(json.dumps(out,indent=2)+'\n')
drives={}
for n,spec in specs.items():
 m,_=build(n)
 drives[n]=[dict(joint=m.joint(i).name,**spec['limits'][m.joint(i).name]) for i in m.actuator_trnid[3:,0]]
(sim/'feasibility/drives.json').write_text(json.dumps(drives,indent=2)+'\n')
