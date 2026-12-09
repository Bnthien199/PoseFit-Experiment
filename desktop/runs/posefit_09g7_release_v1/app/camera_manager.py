"""Explicit backend/index capture and bounded, preview-verified discovery."""
import time,traceback,queue
import numpy as np
from .frame_pipeline import Frame,Rate,PROFILES

def capture_loop(source,profile,slot,generation,stop,events,heartbeat):
    import cv2
    from .performance import configure_cv
    configure_cv(cv2)
    cap=None
    try:
        source.validate();settings=PROFILES[profile]
        cap=cv2.VideoCapture(source.replay) if source.replay else cv2.VideoCapture(source.index,getattr(cv2,'CAP_'+source.backend))
        if not cap.isOpened():raise RuntimeError(f'Cannot open {source.key}. Check camera connection/permission and competing apps. No source fallback.')
        if not source.replay:
            cap.set(cv2.CAP_PROP_FRAME_WIDTH,settings['width']);cap.set(cv2.CAP_PROP_FRAME_HEIGHT,settings['height']);cap.set(cv2.CAP_PROP_FPS,settings['fps']);cap.set(cv2.CAP_PROP_BUFFERSIZE,1)
        events.put(('camera_open',dict(source=source.key,backend=cap.getBackendName())))
        seq=0;rate=Rate();fps=cap.get(cv2.CAP_PROP_FPS);delay=1/fps if source.replay and fps>0 else 0
        while not stop.is_set():
            epoch=generation.value
            if delay and stop.wait(delay):break
            ok,image=cap.read();now=time.perf_counter();heartbeat.value=now
            if not ok or image is None or image.size==0:
                if source.replay:events.put(('eof',dict(source=source.key)));break
                raise RuntimeError(f'Camera read failed/disconnected: {source.key}. Reconnect and Start again.')
            if epoch!=generation.value:continue # discard a read that straddled Reset
            if image.ndim!=3 or image.shape[2]!=3:raise RuntimeError('Camera returned a non-BGR frame')
            h,w=image.shape[:2]
            # Exact original processing resize; full aspect ratio, no crop/flip.
            if w>640:image=cv2.resize(image,(640,round(h*640/w)),interpolation=cv2.INTER_AREA)
            seq+=1;slot.put(Frame(epoch,seq,now,source.key,image,(w,h),rate.add(now)))
    except BaseException as exc:
        events.put(('error',dict(stage='camera',message=str(exc),traceback=traceback.format_exc())))
    finally:
        try:
            if cap is not None:cap.release()
            events.put(('capture_closed',{}))
        except BaseException as exc:events.put(('error',dict(stage='camera cleanup',message=str(exc),traceback=traceback.format_exc())))

def probe(source,output,phase=None):
    import cv2
    cap=None
    try:
        from .bundle_guard import validate_release
        validate_release()  # Discover only after release/assets/dependencies validate; never open an invalid release.
        if phase is not None:phase.value=1
        source.validate();cap=cv2.VideoCapture(source.index,getattr(cv2,'CAP_'+source.backend))
        if not cap.isOpened():raise RuntimeError('not available')
        ok,frame=cap.read()
        if not ok or frame is None or frame.size==0:raise RuntimeError('no preview frame')
        result=dict(index=source.index,backend=source.backend,actual_backend=cap.getBackendName(),width=frame.shape[1],height=frame.shape[0],verified_preview=True,name=None,identity='index/backend only')
    except Exception as exc:result=dict(index=source.index,backend=source.backend,verified_preview=False,error=str(exc))
    finally:
        if cap is not None:cap.release()
    output.put(result)

class Discovery:
    def __init__(self,ctx,probe_target=probe):
        self.ctx=ctx;self.probe_target=probe_target;self.job=None;self.pending=[];self.results=[];self.active=False;self.retiring=[];self.phase=None;self.opening=None
    @property
    def cleaning(self):return bool(self.retiring)
    def start(self,backend,indices=range(4)):
        from .frame_pipeline import Source
        self.cancel();self.pending=[Source(i,backend) for i in indices];self.results=[];self.active=True;self._next()
    def _next(self):
        if self.retiring:return
        if not self.pending:self.active=False;self.job=None;return
        self.source=self.pending.pop(0);self.phase=self.ctx.RawValue('i',0);self.opening=None;self.q=self.ctx.Queue(1);self.job=self.ctx.Process(target=self.probe_target,args=(self.source,self.q,self.phase),daemon=True);self.job.start();self.started=time.perf_counter()
    def poll(self):
        self.reap()
        if not self.active:return None
        if self.job is None:self._next();return None
        now=time.perf_counter()
        if self.phase is not None and self.phase.value and self.opening is None:self.opening=now
        expired=(now-self.started>60) if self.opening is None else (now-self.opening>15)
        result=None
        try:result=self.q.get_nowait()
        except queue.Empty:pass
        if result is not None or not self.job.is_alive() or expired:
            if result is None:
                code=('RELEASE_VALIDATION_TIMEOUT' if self.opening is None else 'CAMERA_OPEN_READ_TIMEOUT') if expired else 'PROBE_PROCESS_EXIT'
                result=dict(index=self.source.index,backend=self.source.backend,verified_preview=False,error=code,validation_complete=self.opening is not None)
            self.cancel_job();self.results.append(result);self._next();return result
    def cancel_job(self):
        if self.job is not None:
            if self.job.is_alive():self.job.terminate()
            self.retiring.append(dict(job=self.job,q=self.q,since=time.perf_counter(),killed=False));self.job=None
        self.reap()
    def reap(self):
        for item in list(self.retiring):
            job=item['job'];job.join(timeout=0)
            if job.is_alive():
                if not item['killed'] and time.perf_counter()-item['since']>1:
                    job.kill();item['killed']=True
                continue
            job.close();item['q'].close();self.retiring.remove(item)
    def cancel(self):self.active=False;self.pending=[];self.cancel_job()
