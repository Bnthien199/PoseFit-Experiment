"""Adapter over the hash-bound PACKET_US_V2 runtime; no legacy fallback."""
from pathlib import Path
import sys,time,hashlib,os,uuid
from clock_runtime.diagnostics import TraceRecorder,side_observations,source_token,POLICIES
import numpy as np
from .frame_pipeline import Result,Rate
from .release_paths import project_root
from .bundle_guard import preflight
from .performance import configure_cv,mode,BoundedProfiler

ROOT=project_root()
from .release_config import RUNTIME_SHA256 as RUNTIME_SHA
def production():
    from . import release_config as config
    from .bundle_guard import _runtime
    if ROOT!=project_root() or hashlib.sha256((ROOT/config.RUNTIME_RELATIVE).read_bytes()).hexdigest()!=config.RUNTIME_SHA256:
        raise RuntimeError('Production runtime hash changed. No fallback to legacy or08F.')
    return _runtime(ROOT)

class PoseFitAdapter:
    def __init__(self):
        self.pose=None
        self.performance_mode=mode()
        self._perf=BoundedProfiler() if os.environ.get("POSEFIT_PERF_DIAGNOSTICS","")=="1" else None
        self.quality_mode=os.environ.get("POSEFIT_QUALITY_MODE","DIAGNOSTIC_ONLY")
        if self.quality_mode not in ("OFF","DIAGNOSTIC_ONLY"):raise ValueError("Unsupported quality mode; no experimental gate in application")
        self.quality_analyzer=None;self.quality_journal=None
        self._counter_policy=os.environ.get("POSEFIT_COUNTER_POLICY","P0")
        if self._counter_policy not in POLICIES:raise ValueError("Unsupported counter policy; P2 has no approved continuity contract")
        self.trace=None;self._source=None
        trace_name=os.environ.get("POSEFIT_COUNTER_TRACE","")
        if trace_name and self._counter_policy!="P1":raise ValueError("Persistent trace requires explicit P1")
        if self._counter_policy=="P1":
            if trace_name and (not trace_name.replace("_","").replace("-","").isalnum() or len(trace_name)>64):raise ValueError("Trace name invalid")
            from .release_paths import current_release
            path=current_release().release/"logs"/(trace_name+"_"+uuid.uuid4().hex[:12]+".jsonl") if trace_name else None
            self.trace=TraceRecorder(path=path)
        loaded=preflight();self.r=loaded.runtime;self.classifier=loaded.classifier;self.bundle_diagnostics=dict(loaded.diagnostics,counter_policy=self._counter_policy,trace_enabled=self.trace is not None,persistent_trace=bool(trace_name))
        if self.quality_mode=='DIAGNOSTIC_ONLY':
            self.quality_analyzer=self.r.QualityAnalyzer()
            prefix=os.environ.get('POSEFIT_QUALITY_LOG','')
            if prefix:
                if not prefix.replace('_','').replace('-','').isalnum() or len(prefix)>64:raise ValueError('Invalid quality log prefix')
                from clock_runtime.landmark_quality import QualityJournal
                from .release_paths import current_release
                self.quality_journal=QualityJournal(current_release().release/'logs'/(prefix+'_'+uuid.uuid4().hex[:12]+'.quality.jsonl'))
        self.bundle_diagnostics.update(quality_mode=self.quality_mode,quality_contract=self.r.QUALITY_CONTRACT,quality_log_enabled=self.quality_journal is not None)
        self.bundle_diagnostics.update(configure_cv(self.r.cv2))
        self.connections=tuple(self.r.mp.solutions.pose.POSE_CONNECTIONS)
        self._model_ms=0.
        original_infer=self.classifier.infer
        def timed_infer(features):
            started=time.perf_counter()
            output=original_infer(features)
            self._model_ms=(time.perf_counter()-started)*1000
            return output
        self.classifier.infer=timed_infer
        self.tracker=self.r.Tracker()
        if self.trace:self.trace.bind(self.tracker)
        self.pose=self.r.TimestampedPose(model_complexity=1,smooth_landmarks=True,enable_segmentation=False,min_detection_confidence=.6,min_tracking_confidence=.6)
        self.rate=Rate();self.generation=None
    def reset(self,generation):
        if self.quality_analyzer:self.quality_analyzer.reset()
        if self.trace and self.generation is not None:self.trace.lifecycle(self.tracker,'SOURCE_CHANGED' if getattr(self,'_source_changed',False) else 'USER_RESET')
        self.pose.reset();self.classifier.reset();self.tracker=self.r.Tracker();self.generation=generation;self.rate=Rate()
        if self.trace:self.trace.bind(self.tracker)
    def process(self,frame,dropped=0):
        self._source_changed=self._source is not None and self._source!=frame.source
        if self.generation!=frame.generation:self.reset(frame.generation)
        self._source=frame.source
        start=time.perf_counter();r=self.r;stamp=r.packet_time(frame.captured)
        color_started=time.perf_counter()
        rgb=r.cv2.cvtColor(frame.image,r.cv2.COLOR_BGR2RGB);rgb.flags.writeable=False
        color_ms=(time.perf_counter()-color_started)*1000
        t0=time.perf_counter();pose=r.TimestampedPose.process(self.pose,rgb,stamp);t1=time.perf_counter()
        quality_lm=None;quality_body={}
        label=activity='No Pose';confidence=0.;landmarks=();mlp=tracker_ms=geometry_ms=extraction_ms=0.;self._model_ms=0.
        if pose.pose_landmarks:
            lm=pose.pose_landmarks.landmark
            g=time.perf_counter();body=r.geometry(lm,rgb.shape[1],rgb.shape[0],self.tracker.sides);geometry_ms=(time.perf_counter()-g)*1000
            quality_lm=lm;quality_body=body
            previous_inference=self.classifier.last_inference
            c=time.perf_counter();label,confidence=self.classifier.update(lm,frame.captured);mlp=(time.perf_counter()-c)*1000
            if self.trace:self.trace.frame(source_token(frame.source),frame.sequence,stamp,label,confidence,body,side_observations(lm,rgb.shape[1],rgb.shape[0],r.calculate_angle),True,inference_updated=self.classifier.last_inference!=previous_inference,confidence_threshold=self.classifier.threshold)
            c=time.perf_counter();activity=self.tracker.update(body,label,stamp);tracker_ms=(time.perf_counter()-c)*1000
            extraction_started=time.perf_counter()
            values=np.array([[p.x,p.y,p.z,p.visibility] for p in lm],dtype=np.float64) if self.performance_mode=='SAFE' else None
            if self.performance_mode=='SAFE':quality_lm=values
            if len(lm)==33 and (np.isfinite(values).all() if values is not None else np.isfinite([[p.x,p.y,p.z,p.visibility] for p in lm]).all()):
                landmarks=(tuple((float(v[0]),float(v[1]),float(v[3])) for v in values) if values is not None else tuple((float(p.x),float(p.y),float(p.visibility)) for p in lm))
            extraction_ms=(time.perf_counter()-extraction_started)*1000
        else:
            self.classifier.reset()
            if self.trace:self.trace.frame(source_token(frame.source),frame.sequence,stamp,'Unknown',0.,None,None,False)
            c=time.perf_counter();self.tracker.update(None,'Unknown',stamp);tracker_ms=(time.perf_counter()-c)*1000
        quality=None;quality_started=time.perf_counter()
        if self.quality_analyzer:
            quality=self.quality_analyzer.analyze(quality_lm,rgb.shape[1],rgb.shape[0],quality_body,r.packet_us(stamp))
            if self.quality_journal:self.quality_journal.write(source_token(frame.source),frame.sequence,r.packet_us(stamp),quality)
        quality_ms=(time.perf_counter()-quality_started)*1000
        end=time.perf_counter();t=self.tracker
        if self._perf:
            self._perf.add('pose_ms',(t1-t0)*1000);self._perf.add('processing_ms',(end-start)*1000);self._perf.add('quality_ms',quality_ms)
        return Result(frame.generation,frame.sequence,frame.captured,end,frame.source,rgb,landmarks,self.connections,label,confidence,activity,t.squat.count,t.pushup.count,t.plank.current,t.plank.total,t.plank.best,t.plank.state,t.squat.state,t.pushup.state,t.hint,frame.capture_size,frame.capture_fps,self.rate.add(end),dropped,(('bgr_rgb_ms',color_ms),('pose_ms',(t1-t0)*1000),('landmark_extraction_ms',extraction_ms),('mlp_inference_ms',self._model_ms),('classifier_update_ms',mlp),('geometry_ms',geometry_ms),('tracker_ms',tracker_ms),('processing_ms',(end-start)*1000),('quality_ms',quality_ms)),quality=quality)
    @property
    def counter_policy(self):return self._counter_policy
    def close(self):
        if self._perf and not getattr(self,'_perf_saved',False):
            from .release_paths import current_release
            self._perf.save(current_release().release/'logs','adapter_performance');self._perf_saved=True
        if self.quality_journal:self.quality_journal.close()
        if self.trace and not self.trace.closed:
            self.trace.lifecycle(self.tracker,'SESSION_STOPPED');self.trace.close()
        if self.pose is not None:self.pose.close();self.pose=None
