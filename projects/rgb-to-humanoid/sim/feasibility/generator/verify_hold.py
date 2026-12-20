"""Only the pre-descent hold gates determine the grasp map."""
from grasp_phase import sources,eligible,c,dest
import csv,io,json,hashlib,sys,numpy as np
from pathlib import Path

def decide(s,a,pair):
 if not a['runs']:return 'obstructed',a['reason']
 if not eligible(s,a):return 'short','Insufficient hold'
 if any(x['minJ'] is not None and x['minJ']<=0 for x in pair):return 'review','Flex inversion'
 if any(x['rate']>1 for x in pair):return 'review','Joint speed'
 if any(x['penetration']>=2 or x['deck'] for x in pair):return 'collision','Contact limit'
 if any(not x['last'] for x in pair):return 'lost','Contact or clearance lost'
 if s=='p123' and min(x['bilateral'] for x in pair)<145:return 'short','Insufficient bilateral hold'
 return 'held',''

def export(s,hard,writer):
 stem=s+('-new' if hard else '-old')
 audit=dest/(stem+'-hold.json')
 files.append(audit)
 pairs=json.load(open(audit))
 summary={}
 for stage,path in sources(s,hard):
  files.append(path)
  rows=json.load(open(path))['rows']
  cases=[(r,a) for r in rows for a in r['cases']]
  results=[]
  for (r,a),pair in zip(cases,pairs[stage],strict=True):
   assert eligible(s,a)==(pair is not None)
   if pair:
    assert len(pair)==2 and all(np.isfinite([x['rate'],x['penetration']]).all() for x in pair)
    if hard:assert min(x['minJ'] for x in pair)>0
   decision,reason=decide(s,a,pair)
   results.append([decision,reason])
   writer.writerow([s,'strain' if hard else 'original',stage,r['hand'],r['direction'],r['twist'],a['mu'],a['offset'],decision,reason]+([x['held'] for x in a['runs']] or ['',''])+([x[k] for x in pair for k in ['last','rate','penetration','deck','bilateral','minJ']] if pair else ['']*12))
  summary[stage]=results
  print(stem,stage,[sum(label[0]=='held' for label,(r,a) in zip(results,cases) if r['hand']==h) for h in c.hands],flush=True)
 write(dest/(stem+'-scores.json'),summary)
def write(p,d):
 if record:c.save(p,d)
 assert json.load(open(p))==d
if __name__=='__main__':
 record='--record' in sys.argv
 buf=io.StringIO();w=csv.writer(buf,lineterminator='\n')
 w.writerow(['sku','material','stage','hand','direction','twist_deg','mu','offset_mm','grasp','reason','held_1ms','held_0.5ms']+[k+'_'+dt for dt in ['1ms','0.5ms'] for k in ['last_loaded','speed_ratio','penetration_mm','deck','bilateral','minJ']])
 files=[Path('grasp_phase.py'),Path('verify_hold.py')]
 for s in ['p123']:
  export(s,False,w)
  if s in ['p123','p062']:export(s,True,w)
 csvfile=dest/'grasp.csv'
 if record:csvfile.write_text(buf.getvalue())
 assert csvfile.read_text()==buf.getvalue()
 write(dest/'hold-manifest.json',{str(i)+'-'+p.name:hashlib.sha256(p.read_bytes()).hexdigest() for i,p in enumerate(files)})
