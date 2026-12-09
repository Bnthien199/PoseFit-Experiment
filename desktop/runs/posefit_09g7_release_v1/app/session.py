"""Nonblocking parent-side lifecycle. Native calls live in owned subprocesses."""
import multiprocessing as mp,time,queue,json,uuid
from pathlib import Path
from collections import deque
from .frame_pipeline import SharedLatestFrame,FrameGate,Result,percentiles
from .camera_manager import capture_loop
from .inference_worker import inference_loop
from .event_history import EventHistory

class Session:
    def __init__(self,log_dir=None,capture_target=capture_loop,inference_target=inference_loop):
        self.ctx=mp.get_context('spawn');self.capture_target=capture_target;self.inference_target=inference_target
        self.status='Idle';self.generation=0;self.jobs=[];self.context=None;self.source=None;self.last=None;self.error='';self.events=EventHistory(2048);self.samples=deque(maxlen=1800);self.pending=None
        self.log_dir=Path(log_dir) if log_dir else None
        if self.log_dir:self.log_dir.mkdir(parents=True,exist_ok=True)
    def log(self,kind,data):
        item=dict(event=kind,monotonic=time.perf_counter(),generation=self.generation,**data);self.events.append(item)
        if self.log_dir:
            with (self.log_dir/'events.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(item,default=str)+'\n')
    def start(self,source,profile='BALANCED'):
        if self.status not in ('Idle','Stopped','Error'):raise RuntimeError('Stop the current session before Start')
        source.validate();self.generation+=1;self.source=source;self.profile=profile;self.error='';self.last=None;self.samples.clear();self.gate=FrameGate();self.status='Loading model';self.started=time.perf_counter()
        c=self.ctx;self.epoch=c.RawValue('q',self.generation);self.stop_event=c.Event();self.slot=SharedLatestFrame(c);self.results=c.Queue(2);self.messages=c.Queue(32);self.heartbeat=c.RawValue('d',0.)
        self.context=True;self.capture=None
        self.inference=c.Process(target=self.inference_target,args=(source,self.slot,self.epoch,self.stop_event,self.results,self.messages),name='PoseFit-inference',daemon=True)
        self.jobs=[self.inference];self.inference.start();self.log('start',dict(source=source.key,mode=source.mode,profile=profile))
    def reset(self):
        if self.status!='Running':return
        self.generation+=1;self.epoch.value=self.generation;self.last=None;self.gate=FrameGate();self.samples.clear();self.log('reset',{})
    def switch(self,source,profile):
        self.pending=(source,profile)
        if self.context:self.stop()
        else:self.pending=None;self.start(source,profile)
    def stop(self,reason='operator'):
        if not self.context:return
        if self.status=='Stopping':return
        self.generation+=1;self.epoch.value=self.generation;self.stop_event.set();self.last=None;self.status='Stopping';self.stopping=time.perf_counter();self.log('stop_requested',dict(reason=reason))
    def fail(self,message):
        self.error=message;self.log('failure',dict(message=message));self.pending=None;self.stop('error')
    def _finish(self):
        for job in self.jobs:job.join(0);job.close()
        self.results.close();self.messages.close();self.context=None;self.jobs=[];self.status='Error' if self.error else 'Stopped'
        summary=dict(source=self.source.key if self.source else None,samples=len(self.samples),processing_ms_p50_p95=percentiles([x['processing_ms'] for x in self.samples]),frame_age_ms_p50_p95=percentiles([x['age_ms'] for x in self.samples]),error=self.error)
        self.log('stopped',summary)
        if self.log_dir:
            (self.log_dir/f'session_{uuid.uuid4().hex[:12]}.json').write_text(json.dumps(dict(summary=summary,samples=list(self.samples)),indent=2),encoding='utf-8')
        if self.pending:
            source,profile=self.pending;self.pending=None;self.start(source,profile)
    def can_publish(self,result):
        """CURRENT observation eligibility at this instant on the parent/Qt thread.

        Recheck at acceptance, final return, GUI assignment and deferred paint.
        Age/staleness remains a separate existing display policy while Running.
        """
        return (isinstance(result,Result) and bool(self.context) and self.status=='Running'
                and not self.error and self.source is not None
                and result.generation==self.generation==self.epoch.value
                and result.source==self.source.key and not self.stop_event.is_set()
                and bool(self.jobs) and all(job.is_alive() for job in self.jobs))
    def poll(self):
        if not self.context:return None
        now=time.perf_counter();fresh=None
        for _ in range(32):
            try:kind,data=self.messages.get_nowait()
            except queue.Empty:break
            self.log(kind,data)
            if kind=='ready' and self.status=='Loading model':
                self.status='Opening camera';self.opening=now
                self.capture=self.ctx.Process(target=self.capture_target,args=(self.source,self.profile,self.slot,self.epoch,self.stop_event,self.messages,self.heartbeat),name='PoseFit-capture',daemon=True)
                self.jobs.append(self.capture);self.capture.start()
            elif kind=='camera_open' and self.status=='Opening camera':self.status='Running';self.opening=now
            elif kind=='error':self.fail(f"{data.get('stage')}: {data.get('message')}")
            elif kind=='eof':self.stop('replay EOF')
        for _ in range(3):
            try:result=self.results.get_nowait()
            except queue.Empty:break
            if self.can_publish(result) and self.gate.accept(result.generation,result.sequence,result.captured,self.generation):
                self.last=fresh=result;sample=dict(result.timings);sample.update(capture_fps=result.capture_fps,processing_fps=result.process_fps,age_ms=(time.perf_counter()-result.captured)*1000,dropped=result.dropped,sequence=result.sequence,generation=result.generation,label=result.label,squat=result.squat,pushup=result.pushup,plank_total=result.plank_total)
                self.samples.append(sample)
        if self.status=='Stopping':
            if now-self.stopping>3:
                for job in self.jobs:
                    if job.is_alive():
                        job.terminate();self.log('forced_shutdown',dict(process=job.name,reason='native call exceeded 3 second graceful stop deadline'))
                self.stopping=now
            if all(not j.is_alive() for j in self.jobs):self._finish()
        else:
            if self.status=='Loading model' and now-self.started>60:self.fail('Model initialization timed out')
            elif self.status=='Opening camera' and now-self.opening>15:self.fail('Camera opening timed out after 15 seconds; closing the selected source')
            elif self.status=='Running' and now-(self.heartbeat.value or self.opening)>5:self.fail('Camera stalled for 5 seconds; closing the selected source')
            elif any(not j.is_alive() for j in self.jobs):self.fail('A worker exited unexpectedly; see diagnostic log')
        # A result accepted above may have been invalidated by a later failure,
        # Stop, cleanup or auto-restart in this very poll. Use final state.
        return fresh if self.can_publish(fresh) else None
