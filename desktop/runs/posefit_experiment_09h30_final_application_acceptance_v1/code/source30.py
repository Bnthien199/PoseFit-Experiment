from common30 import *
import cv2,numpy as np
class RecordingSource:
 def __init__(self,rid):
  rec=next(r for r in rows(BASE/'reference/COHORT.csv') if r['recording_id']==rid);self.path=next(p for p in [H28/'cache/videos'/f'{rid}.avi',H27/'cache/videos'/f'{rid}.avi'] if p.exists());assert sha(self.path)==rec['video_sha256'];self.key='RECORDING:'+rid;self.i=0;self.closed=False;self.cap=cv2.VideoCapture(str(self.path),cv2.CAP_FFMPEG)
  if not self.cap.isOpened():self.cap.release();raise ValueError('Original RGB source unavailable')
  with np.load(H8/'private/pose_cache'/f'{rid}.npz') as z:self.ns=z['capture_ns'].copy()
  if any(round((int(b)-int(self.ns[0]))/1000)<=round((int(a)-int(self.ns[0]))/1000) for a,b in zip(self.ns,self.ns[1:])):self.close();raise ValueError('Source packet clock not increasing')
 def next(self):
  if self.closed:raise RuntimeError('Source closed')
  if self.i>=len(self.ns):
   if self.cap.read()[0]:raise ValueError('Unexpected extra RGB frame')
   return None
  ok,image=self.cap.read()
  if not ok:self.close();raise ValueError('Premature RGB EOF')
  i=self.i;self.i+=1;return image,int(self.ns[i])-int(self.ns[0]),self.key,i
 def close(self):self.cap.release();self.closed=True
class CameraSource:
 def __init__(self,index=0,backend='DSHOW'):
  if backend not in ('DSHOW','MSMF') or not 0<=index<=63:raise ValueError('Invalid camera source')
  self.cap=cv2.VideoCapture(index,getattr(cv2,'CAP_'+backend));self.closed=False;self.key=f'CAMERA:{backend}:{index}';self.origin=None;self.i=0
  if not self.cap.isOpened():self.close();raise RuntimeError('Camera unavailable')
  self.cap.set(cv2.CAP_PROP_FRAME_WIDTH,640);self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT,480);self.cap.set(cv2.CAP_PROP_FPS,30)
 def next(self):
  if self.closed:raise RuntimeError('Source closed')
  ok,image=self.cap.read();now=time.perf_counter_ns()
  if not ok:raise RuntimeError('Camera read failed;no state update')
  if self.origin is None:self.origin=now
  i=self.i;self.i+=1;return image,now-self.origin,self.key,i
 def close(self):self.cap.release();self.closed=True
