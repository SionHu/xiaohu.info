"""Input signature and thresholds shared by the agent, physics generator and CI."""
from catalog_gate import root,require,read
from hashlib import sha256

def inputs(item):
 folder=root/item['id']
 paths=[root/f for f in ('packages.js','dog.js','bags.js','catalog.js','generator/render_views.mjs','generator/fidelity.py','generator/collision_audit.py','generator/packaged.py','generator/mesh_gate.py')]
 if item['id']=='beef-profile':paths.append(folder/'can.glb')
 if item['id'] in ('p062','p123'):paths.append(folder/'0.json')
 paths.extend(folder/view['file'] for view in item['views'].values())
 return sha256(b''.join(sha256(p.read_bytes()).digest() for p in paths)).hexdigest()

def approved(sku):
 manifest=read(root/'inventory.json')
 item=next((r for r in manifest['items'] if sku.lower() in (r['id'],r['sku'].lower())),None)
 require(item is not None,'No reference model for '+sku)
 row=read(root/'fidelity.json').get(item['id'],{})
 require(row.get('signature')==inputs(item),'Mesh or photos changed. Re-run fidelity review for '+sku)
 require(row['sourceHashes']=={k:v['sha256'] for k,v in item['views'].items()},'Source mismatch')
 require(row['maxRelativeError']<=.06,'Check scale for '+sku)
 views=set(item['views'])-{'panel'}
 require(set(row['views'])==views and 'front' in views,'Incomplete views')
 for v in row['views'].values():
  require(.8<=v['silhouetteIoU']<=1 and 0<=v['colorMAE']<=.20,'Image mismatch for '+sku)
 if item['id'] in ('p046','p010'):
  require(set(row['collisionIoU'])=={'front','right'} and min(row['collisionIoU'].values())>=.85,'Collision mismatch')
 return row
