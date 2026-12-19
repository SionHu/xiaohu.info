"""Read a local RGB excerpt or a HuRo stage 4+ Parquet. No simulator labels."""
import argparse,json,hashlib
from pathlib import Path
import numpy as np

def from_rgb(path,times):
 import cv2,mediapipe as mp
 from mediapipe.tasks.python import vision
 model=Path(__file__).resolve().parents[2]/'retail/vision/hand.task'
 options=vision.HandLandmarkerOptions(base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
  num_hands=2,min_hand_detection_confidence=.23,min_hand_presence_confidence=.25)
 cap=cv2.VideoCapture(str(path));fps=cap.get(cv2.CAP_PROP_FPS)
 if not cap.isOpened() or not fps:raise ValueError('Unable to decode clip')
 try:
  with vision.HandLandmarker.create_from_options(options) as det:
   for t in times:
    cap.set(cv2.CAP_PROP_POS_FRAMES,round(t*fps))
    ok,im=cap.read()
    if not ok:raise ValueError('Missing RGB frame at '+str(t))
    im=cv2.resize(im,None,fx=820/max(im.shape),fy=820/max(im.shape))
    r=det.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=cv2.cvtColor(im,cv2.COLOR_BGR2RGB)))
    if not r.hand_landmarks:raise ValueError('Missing hand at '+str(t))
    j=max(range(len(r.handedness)),key=lambda i:r.handedness[i][0].score)
    yield [[p.x,p.y,p.z] for p in r.hand_world_landmarks[j]]
 finally:cap.release()

def from_huro(table,side,indices):
 import pyarrow.parquet as pq
 rows=pq.read_table(table,columns=['hands']).column(0)
 for i in indices:
  if i<0 or i>=len(rows):raise ValueError('Frame outside segment')
  hands=[h for h in (rows[i].as_py() or []) if h['side']==side and h.get('kpts3d') is not None]
  if not hands:raise ValueError('No valid hand at row '+str(i))
  yield np.asarray(max(hands,key=lambda h:h['conf'])['kpts3d']).reshape(21,3).tolist()

if __name__=='__main__':
 parser=argparse.ArgumentParser()
 parser.add_argument('manifest',type=Path)
 parser.add_argument('output',type=Path)
 args=parser.parse_args();out={}
 for sku,src in json.loads(args.manifest.read_text()).items():
  path=args.manifest.parent/src['path']
  if 'sha256' in src:
   with path.open('rb') as f:
    if hashlib.file_digest(f,'sha256').hexdigest()!=src['sha256']:raise ValueError('Clip checksum mismatch for '+sku)
  times=src['seconds']
  if 'rows' in src:
   points=list(from_huro(path,src['side'],src['rows']))
  else:points=list(from_rgb(path,times))
  assert np.shape(points)==(len(times),21,3) and np.isfinite(points).all()
  out[sku]=dict(seconds=times,points=points)
 args.output.write_text(json.dumps(out,allow_nan=False))
