"""Portable CPU entry point. Invoke with Python 3.12 from any directory."""
import argparse,os,sys,subprocess,shutil,tempfile,platform,hashlib
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
HERE=Path(__file__).resolve().parent
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument('action',choices=['smoke','verify','run'])
 ap.add_argument('--out',type=Path,default=Path.home()/'.cache'/'p123-lab')
 ap.add_argument('--workers',type=int,default=min(6,os.cpu_count() or 1))
 args=ap.parse_args()
 if not __debug__ or args.workers<1:ap.error('Use Python without -O and at least one worker')
 work=args.out.expanduser().resolve()
 if work.is_relative_to(HERE.parents[4]):ap.error('Choose an output location outside the website repository')
 work.mkdir(parents=True,exist_ok=True)
 os.chdir(HERE)
 for var in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS']:
  os.environ[var]='1'
 os.environ['PYTHONDONTWRITEBYTECODE']='1'
 sys.dont_write_bytecode=True
 # Isolate both C build and Python module lookup from installed or stale binaries.
 with tempfile.TemporaryDirectory(dir=work) as tmp:
  target=Path(tmp)/'libstrain.so'
  shutil.copy('strain.py',tmp)
  subprocess.run([os.environ.get('CC','cc'),'-O3','-shared','-fPIC','strain.c','-o',str(target),'-lm'],check=True)
  sys.path.insert(0,tmp)
  import optimize_p123 as lab
  from stationary import evaluate,fail,seed
  from verify_stationary import verify
  lab.c.approved('p123')
  if args.action=='verify':
   verify(lab.root)
   return
  if args.action=='smoke':
   for h in lab.c.hands:
    p=seed(h,27);p['shift'][0]+=.012
    for sub in (1,2):
     r=evaluate(p,.6,3,sub,lab.controls[1])
     assert 'blocked' not in r and r['minJ']>0 and r['trigger'] is not None
     print(h,1/sub,'ms',fail(r),r['held'],'hold samples',flush=True)
   return
  key=lab.source()
  build=hashlib.sha256(target.read_bytes()).hexdigest()[:16]
  os.environ.update(P123_KEY=key,P123_CACHE=str(work/'cache'/build))
  (Path(os.environ['P123_CACHE'])/key).mkdir(parents=True,exist_ok=True)
  folder=work/'runs'/key/build
  folder.mkdir(parents=True,exist_ok=True)
  lab.root=folder
  with ProcessPoolExecutor(args.workers) as pool:
   search=lab.fit(pool)
   lab.test(pool,search)
  verify(folder,record=True)
  print('Verified local output',folder)
if __name__=='__main__':main()
