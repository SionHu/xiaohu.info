"""Run in this directory with Python, opencv-python, numpy and scipy."""
import cv2, numpy as np, json,hashlib
from scipy.signal import find_peaks
from pathlib import Path
path=Path('stocking.mp4')
meta=json.loads(Path('aisle.json').read_text())
# Human annotations: bottom label center in 300x169 preview, horizontal
# drift of stack axis per vertical pixel. No row counts supplied.
anchors=[(162,64,.04),(132,58,.14),(135,59,.15),(131,58,.16),
 (107,64,.18),(130,60,.10),(119,61,.16),(119,60,.16),
 (116,61,.16),(110,60,.16),(106,63,.18),(112,62,.13),
 (92,53,.21),(88,54,.22),(105,53,.16),(119,58,.15),
 (87,61,.2),(98,62,.2),(98,61,.18),(90,61,.19),
 (107,60,.16),(89,59,.2),(87,62,.2),(107,55,.16)]
cap=cv2.VideoCapture(str(path))
events=[]
for i,((x,y,slope),start,end) in enumerate(zip(anchors,meta['starts'],meta['ends'])):
    frame=round((end+{16:.72,19:.1}.get(i,.39))*60)
    cap.set(cv2.CAP_PROP_POS_FRAMES,frame)
    ok,img=cap.read()
    assert ok
    im=cv2.resize(img,(1200,676),interpolation=cv2.INTER_AREA)
    hsv=cv2.cvtColor(im,cv2.COLOR_BGR2HSV)
    H,S,V=cv2.split(hsv)
    mask=((H<10)|(H>170))&(S>75)&(V>65)
    rows=np.arange(4*(y+13))
    xs=np.rint(4*x+(rows-4*y)*slope).astype(int)
    score=mask[rows[:,None],xs[:,None]+np.arange(-27,28)].mean(1)
    score=np.convolve(score,np.ones(7)/7,'same')
    peaks=find_peaks(score,height=.46,prominence=.15,distance=31)[0]
    print(i+1,len(peaks),peaks,score[peaks].round(2))
    row=len(peaks)
    if not row or (row!=1 and (not events or row!=events[-1]['row']+1)):
        raise ValueError(f'Check label detection at {frame/60:.2f}s')
    col=(events[-1]['column'] if events else 0)+int(row==1)
    events.append(dict(id=i+1,start=start,release=end,evidenceFrame=frame,
        column=col,row=row,labels=[[int(xs[j]),int(j)] for j in peaks],
        instruction=f'Place a can in stack {col} at level {row}.'))
task=dict(source=meta['source'],sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
          fps=60,clip=[354,400],imageSize=[1200,676],events=events,
          method='Reviewed RGB event times and stack axes. Red label peaks give height. A return to one starts the next column. Physical dimensions are assumed.')
Path('task.json').write_text(json.dumps(task,indent=2)+'\n')
