from common30 import *
from engine30 import Engine
from source30 import RecordingSource,CameraSource
from PySide6 import QtCore
import threading,traceback
class Worker(QtCore.QThread):
 packet=QtCore.Signal(object);complete=QtCore.Signal(object)
 def __init__(self,loaded,bundle,source,session,limit=0,pace=True):
  super().__init__();self.loaded=loaded;self.bundle=bundle;self.spec=dict(source);self.session=session;self.revision=0;self.lock=threading.Lock();self.stopping=threading.Event();self.ack=threading.Event();self.ack.set();self.limit=limit;self.pace=pace;self.receipt=None
 def current_token(self):
  with self.lock:return self.session,self.revision
 def request_reset(self):
  with self.lock:self.revision+=1;token=(self.session,self.revision)
  self.ack.set();return token
 def halt(self):self.stopping.set();self.ack.set()
 def run(self):
  engine=source=None;frames=0;error=None;released=False;start=time.perf_counter();ready=None;close_ms=None;capture=[];resets=0;token=None;first_ns=None;origin=None
  try:
   engine=Engine(self.loaded,self.bundle);source=RecordingSource(self.spec['recording']) if self.spec.get('recording') else CameraSource(self.spec.get('index',0),self.spec.get('backend','DSHOW'));ready=time.perf_counter();token=self.current_token()
   while not self.stopping.is_set():
    requested=self.current_token()
    if requested!=token:engine.reset();resets+=1;token=requested
    item=source.next()
    if item is None:break
    image,ns,key,index=item;capture.append(time.perf_counter())
    if first_ns is None:first_ns=ns;origin=time.perf_counter()
    if self.pace and self.spec.get('recording'):
     delay=origin+(ns-first_ns)/1e9-time.perf_counter()
     if delay>0 and self.stopping.wait(delay):break
    out=engine.process(image,ns,key,index,token);frames+=1
    if self.stopping.is_set():break
    self.ack.clear();self.packet.emit(out)
    while not self.ack.wait(.025):
     if self.stopping.is_set():break
    if self.limit and frames>=self.limit:break
  except BaseException as exc:error=f'{type(exc).__name__}: {exc}';text(BASE/'logs'/f'worker_{self.session}_{self.spec.get("backend","video")}.txt',traceback.format_exc())
  finally:
   closing=time.perf_counter()
   try:
    if source:source.close();released=not source.cap.isOpened()
   except BaseException as exc:error=(error or '')+';SOURCE_CLOSE:'+str(exc)
   try:
    if engine:engine.close()
   except BaseException as exc:error=(error or '')+';ENGINE_CLOSE:'+str(exc)
   close_ms=(time.perf_counter()-closing)*1000
   self.receipt=dict(session=self.session,source=self.spec,frames=frames,resets=resets,error=error,released=released,startup_ms=(ready-start)*1000 if ready else None,shutdown_ms=close_ms,elapsed_seconds=time.perf_counter()-start,capture_first=capture[0] if capture else None,capture_last=capture[-1] if capture else None,serial_capture_delivery_FPS=(len(capture)-1)/(capture[-1]-capture[0]) if len(capture)>1 else None,pace=self.pace,scope='Single-thread sequential capture+inference+UIack;delivery FPS is not an independent sensor-rate measurement');self.complete.emit(self.receipt)
