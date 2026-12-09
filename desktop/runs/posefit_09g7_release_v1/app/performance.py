"""PERFORMANCE_SAFE_V1: efficiency controls only; never changes source-time semantics."""
from collections import deque
from functools import wraps
from pathlib import Path
import os,time,json,uuid
CONTRACT='PERFORMANCE_SAFE_V1'
ACTIVE_POLL_MS=8
IDLE_POLL_MS=50
MODES=('SAFE','REFERENCE')
def mode():
    value=os.environ.get('POSEFIT_PERFORMANCE_MODE','SAFE')
    if value not in MODES:raise ValueError('Unsupported performance mode; resolution/complexity experiments are offline only')
    return value
def configure_cv(cv2):
    active=mode();before=cv2.getNumThreads()
    # Measuredthread1prototypeincreasedresizecost; preserveOpenCVdefaultinSAFE.
    # BothSAFEandREFERENCEleave native threadsettingunchanged.
    return dict(performance_mode=active,OpenCV_threads_before=before,OpenCV_threads=cv2.getNumThreads(),performance_contract=CONTRACT,OpenCV_thread_policy='UNCHANGED;thread1prototype rejected')
class BoundedProfiler:
    def __init__(self,capacity=512):self.capacity=capacity;self.stages={}
    def add(self,name,elapsed_ms):
        if name not in self.stages:
            if len(self.stages)>=32:return
            self.stages[name]=deque(maxlen=self.capacity)
        self.stages[name].append(float(elapsed_ms))
    def summary(self):
        import numpy as np
        return {k:dict(retained=len(v),mean=float(np.mean(v)),p50=float(np.median(v)),p95=float(np.percentile(v,95)),p99=float(np.percentile(v,99)),max=float(np.max(v))) for k,v in self.stages.items() if v}
    def save(self,folder,prefix):
        p=Path(folder)/(prefix+'_'+uuid.uuid4().hex[:12]+'.json');p.parent.mkdir(parents=True,exist_ok=True)
        with p.open('x',encoding='utf-8') as f:json.dump(dict(contract=CONTRACT,mode=mode(),capacity=self.capacity,stages=self.summary(),scope='Boundedtechnicaltimingsonly,noimages/landmarks/humanidentities;wallclocknotexercisetime'),f,indent=2)
def profiled(name):
    def decorate(fn):
        @wraps(fn)
        def call(self,*a,**kw):
            profiler=getattr(self,'_perf',None)
            if profiler is None:return fn(self,*a,**kw)
            start=time.perf_counter_ns()
            try:return fn(self,*a,**kw)
            finally:profiler.add(name,(time.perf_counter_ns()-start)/1e6)
        return call
    return decorate
