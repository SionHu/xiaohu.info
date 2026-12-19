"""Local release checks for the public retail workspace. Run from this directory."""
from pathlib import Path
from catalog_gate import check,require,read,root
from copy import deepcopy
import subprocess,sys,os,hashlib,json

def invalid_inventory_tests():
 m=read(root/'inventory.json')
 for case in ['missing','url','photo','unverified','trials']:
  records=deepcopy(m['items'])
  x=next(item for item in records if item['sku']=='P062')
  if case=='missing':records.pop()
  if case=='url':x['views']['back']['url']=''
  if case=='photo':x['views']['back']['sha256']='stale'
  if case=='unverified':x['views'].pop('back')
  if case=='trials':x['trials']='discovery/map.json'
  try:check(records,m['approved'])
  except ValueError:continue
  raise RuntimeError('Accepted invalid inventory '+case)

def main():
 require(__debug__,'Use Python without -O')
 subprocess.run([sys.executable,'catalog_gate.py']+(['--local'] if '--local' in sys.argv else []),check=True)
 invalid_inventory_tests()
 for name in ['compare','map','catalog']:
  require("from './inventory.js" in (root/(name+'.js')).read_text(),name+' missing inventory')
 subprocess.run([sys.executable,'verify_pillow.py'],check=True)
 subprocess.run([sys.executable,'verify_packaged.py'],check=True)
 # Scope the fingerprint to simulation inputs and decisions, excluding photographs and UI.
 files=['generator/'+p for p in ['p123.py','pillow.py','pillow_sweep.py','run.py','bag_tools.py','bag_check.py','beef-profile.json']]+['hands.json','p062/discovery/map.json','p062/pillow/map.json','p062/surfaces.json']
 files.extend('p062/'+group+'/'+str(i)+'.json' for group in ['discovery','pillow'] for i in range(270))
 hashes={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in files}
 record=root/'p062/pillow/provenance.json'
 if '--record' in sys.argv:record.write_text(json.dumps(hashes,indent=2)+'\n')
 require(read(record)==hashes,'Physics inputs or results changed. Regenerate and audit the paired run before recording a new release.')
 print('Inventory, model and result checks passed.')
if __name__=='__main__':main()
