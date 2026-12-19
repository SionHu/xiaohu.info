"""Search retailer views by UPC plus optional gallery hits. Run on macOS."""
import sys, json, subprocess, tempfile, unicodedata, hashlib, re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import cv2,numpy as np
base=Path(__file__).resolve().parent
spec=json.loads(Path(sys.argv[1]).read_text())
sku=spec['sku']
assert re.fullmatch('[a-z0-9-]+',sku)
cfg=json.loads((base/(sku+'.json')).read_text())
upc=cfg['upc_candidate']
assert len(upc)==12 and sum(int(x)*(3 if i%2==0 else 1) for i,x in enumerate(upc))%10==0
out=base.parent/sku
out.mkdir(exist_ok=True)
urls=[f'https://www.kroger.com/product/images/xlarge/{v}/00{upc[:-1]}' for v in 'front back left right top bottom'.split()]+spec.get('extra_images',[])
# Refresh a public Chewy gallery when available. Only accept this product slug.
gallery=spec['gallery']
discovered=[]
if re.fullmatch(r'https://www\.chewy\.com/[a-z0-9-]+/dp/\d+',gallery):
 page=subprocess.run(['curl','-fsL','--proto','=https','--max-time','12','--max-filesize','6000000',gallery],capture_output=True)
 if page.returncode==0:
  html=page.stdout.decode(errors='ignore').replace(r'\/','/')
  prefix='https://image.chewy.com/catalog/general/images/'+gallery.split('/')[3]+'-'
  for hit in re.findall(re.escape(prefix)+r'[a-z0-9-]+/img-\d+\.[A-Za-z_0-9]+\.jpg',html):
   discovered.append(re.sub(r'\.[A-Za-z_0-9]+\.jpg$', '._SL1200_QL100_V1_.jpg',hit))
discovered=list(dict.fromkeys(discovered))[:24]
urls=list(dict.fromkeys(urls+discovered))
def get(url):
 try:
  data=subprocess.check_output(['curl','-fsSL','--proto','=https','--max-time','18','--max-filesize','8000000',url])
  img=cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_COLOR)
  if img is not None and min(img.shape[:2])>=600:return data,img
 except (subprocess.CalledProcessError,cv2.error):pass
 return None,None
def norm(t):return unicodedata.normalize('NFKD',t).encode('ascii','ignore').decode().lower()
with tempfile.TemporaryDirectory() as td:
 ocr=td+'/recognize'
 subprocess.run(['swiftc',base/'recognize.swift','-o',ocr],check=True)
 rows=[];files={}
 with ThreadPoolExecutor(4) as pool:
  for url,(raw,img) in zip(urls,pool.map(get,urls)):
   row=dict(url=url,status='unavailable');rows.append(row)
   if raw is None:continue
   digest=hashlib.sha256(raw).hexdigest()
   if digest in files:row.update(status='duplicate');continue
   files[digest]=raw
   path=Path(td)/digest;path.write_bytes(raw)
   text=norm(subprocess.check_output([ocr,path],text=True))
   matches=[s for s in spec['terms'] if s in text]
   hsv=cv2.cvtColor(img,cv2.COLOR_BGR2HSV)
   gold=float(cv2.inRange(hsv,(9,60,75),(35,255,255)).mean()/255)
   tray=cfg.get('geometry')=='tray'
   blue=float(cv2.inRange(hsv,(90,85,80),(120,255,255)).mean()/255)
   front=len(matches)==len(spec['terms']) and (blue>.04 if tray else gold>.035)
   panel=not tray and 'ingredients' in text and 'analysis' in text and spec['formula'].lower() in text.replace(' ','')
   role='panel' if panel else 'front' if front else 'reject'
   row.update(status=role,sha256=digest,matched=matches,blue_fraction=round(blue,4),gold_fraction=round(gold,4),pixels=min(img.shape[:2]))
   print(role,url.split('/')[-1],text[:85],text.find(spec.get('formula','-').lower()),flush=True)
 winners={}
 for role in ['front','panel']:
  options=[r for r in rows if r['status']==role]
  if options:winners[role]=max(options,key=lambda r:(r['pixels'],r['gold_fraction']))
 report=dict(gallery_hits_live=len(discovered),query=spec['query'],upc_candidate=upc,gallery=spec['gallery'],selected=winners,candidates=rows)
 (out/'selection.json').write_text(json.dumps(report,indent=2)+'\n')
 if cfg.get('geometry')=='tray':
  if 'front' not in winners:sys.exit('No qualifying twin tray image')
  (out/'front.jpg').write_bytes(files[winners['front']['sha256']])
  sys.exit(0)
 if len(winners)!=2:sys.exit('Missing confident view. Review selection.json before building.')
 for role,row in winners.items():(out/(role+'.jpg')).write_bytes(files[row['sha256']])
 # The existing template is calibrated only for this packaging and studio angle.
 label=json.loads((base.parent/'beef-profile'/'label.json').read_text())
 label.update(variant=spec['query'],formula=spec['formula'],formula_source=spec['formula_source'])
 for role,row in winners.items():
  name=role+'.jpg'
  label['images'][name]=row['url']
  label['sha256'][name]=row['sha256']
 (out/'label.json').write_text(json.dumps(label,indent=2)+'\n')
