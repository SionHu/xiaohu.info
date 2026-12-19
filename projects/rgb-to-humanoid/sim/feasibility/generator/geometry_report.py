from pathlib import Path
import csv,json,numpy as np
root=Path(__file__).resolve().parents[1]
def read(k):return json.loads(k.read_text())
rows=[]
for mode,path in [('fixed',''),('exact','adaptive'),('rgb','rgb')]:
 a,b=[root/k/path for k in ['beef-pate','beef-profile']]
 old,new=[read(f/'map.json')['cases'] for f in (a,b)]
 assert len(old)==len(new)==81
 for x,y in zip(old,new):
  key={k:x[k] for k in ['id','hand','mass','mu','offset']}
  assert all(y[k]==v for k,v in key.items())
  row=dict(strategy=mode,**key)
  for tag,c,f in [('cylinder',x,a),('profile',y,b)]:
   for field in ['status','error','lift','penetration','held']:
    row[tag+'_'+field]=c[field]
   row[tag+'_peak_normal_N_25Hz']=max(w[2] for w in read(f/(str(c['id'])+'.json')))
  rows.append(row)
print(len(rows),sum(x['cylinder_status']!=x['profile_status'] for x in rows),'changes')
for hand in ['dex1','dex3','brainco']:
 v=[x for x in rows if x['strategy']=='rgb' and x['hand']==hand and x['profile_status']=='stack' and x['cylinder_status']=='stack']
 print(hand,len(v),[round(np.mean([x[g+'_error'] for x in v]),3) for g in ['cylinder','profile']])
with open(root/'geometry.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n');w.writeheader();w.writerows(rows)
