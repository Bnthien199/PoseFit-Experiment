"""Bounded transport, immutable observations and independently measured rates."""
from dataclasses import dataclass
from collections import deque
import math, time, queue
import numpy as np

@dataclass(frozen=True)
class Source:
    index:int=0
    backend:str='DSHOW'
    mode:str='Laptop / USB'
    replay:str=''
    @property
    def key(self):return 'REPLAY: '+self.replay if self.replay else f'{self.backend} / index {self.index}'
    def validate(self):
        if self.index<0 or self.index>63:raise ValueError('Manual camera index must be 0–63.')
        if self.backend not in ('DSHOW','MSMF'):raise ValueError('Choose DirectShow or Media Foundation explicitly.')

PROFILES={
    'BALANCED':dict(width=1280,height=720,fps=30,ui_ms=33),
    'LOW LATENCY':dict(width=640,height=480,fps=30,ui_ms=16),
    'QUALITY':dict(width=1920,height=1080,fps=20,ui_ms=33),
}

@dataclass(frozen=True)
class Frame:
    generation:int
    sequence:int
    captured:float
    source:str
    image:object
    capture_size:tuple
    capture_fps:object=None

@dataclass(frozen=True)
class Result:
    generation:int
    sequence:int
    captured:float
    completed:float
    source:str
    rgb:object
    landmarks:tuple
    connections:tuple
    label:str
    confidence:float
    activity:str
    squat:int
    pushup:int
    plank_current:float
    plank_total:float
    plank_best:float
    plank_state:str
    squat_state:str
    pushup_state:str
    hint:str
    capture_size:tuple
    capture_fps:object
    process_fps:object
    dropped:int
    timings:tuple
    quality:object=None

class Rate:
    def __init__(self,window=3.):self.window=window;self.times=deque()
    def add(self,t):
        if self.times and t<=self.times[-1]:raise ValueError('Rate events must strictly increase')
        self.times.append(t)
        while self.times and self.times[0]<t-self.window:self.times.popleft()
        return self.value(t)
    def value(self,now):
        if len(self.times)<2 or now-self.times[-1]>.75:return None
        return (len(self.times)-1)/(self.times[-1]-self.times[0])

def percentiles(values):
    return (None,None) if not values else tuple(float(x) for x in np.percentile(values,[50,95]))

class FrameGate:
    def __init__(self):self.generation=None;self.seq=-1;self.timestamp=-1.
    def accept(self,generation,sequence,stamp,expected):
        if generation!=expected or not math.isfinite(stamp) or stamp<0:return False
        if generation!=self.generation:self.generation=generation;self.seq=-1;self.timestamp=-1.
        stamp_us=stamp.packet_us if hasattr(stamp,'packet_us') else round(stamp*1e6)
        previous_us=self.timestamp.packet_us if hasattr(self.timestamp,'packet_us') else round(self.timestamp*1e6)
        if sequence<=self.seq or stamp_us<=previous_us:return False
        self.seq=sequence;self.timestamp=stamp;return True

class SharedLatestFrame:
    """One frame slot. Never queues old observations; no lock is held during inference."""
    CAPACITY=640*2160*3
    def __init__(self,ctx):
        self.data=ctx.RawArray('B',self.CAPACITY)
        self.meta=ctx.RawArray('d',9) # generation, seq, time, h,w, raw_w,raw_h,fps,valid
        self.lock=ctx.Lock()
        self.ready=ctx.Event()
    def put(self,frame):
        image=np.ascontiguousarray(frame.image,dtype=np.uint8)
        if image.ndim!=3 or image.shape[2]!=3 or image.size>self.CAPACITY:raise ValueError('Unsupported capture shape/size')
        h,w=image.shape[:2]
        with self.lock:
            np.frombuffer(self.data,dtype=np.uint8,count=image.size)[:]=image.reshape(-1)
            self.meta[:]=[frame.generation,frame.sequence,frame.captured,h,w,*frame.capture_size,frame.capture_fps or 0,1]
        self.ready.set()
    def wait_for_frame(self,source,last_seq=-1,timeout=.05):
        # Clear before checking the slot: a producer between check and wait
        # leaves the Event set. Recheck after every wake/timeout; never invent a frame.
        self.ready.clear()
        frame=self.get(source,last_seq)
        if frame is not None:return frame
        self.ready.wait(timeout)
        return self.get(source,last_seq)
    def get(self,source,last_seq=-1):
        # A bounded lock timeout lets Stop survive a camera process killed in write.
        if not self.lock.acquire(timeout=.05):return None
        try:
            gen,seq,stamp,h,w,rw,rh,fps,valid=self.meta[:]
            if not valid or seq<=last_seq:return None
            image=np.frombuffer(self.data,dtype=np.uint8,count=int(h*w*3)).reshape(int(h),int(w),3).copy()
            image.flags.writeable=False
            return Frame(int(gen),int(seq),stamp,source,image,(int(rw),int(rh)),fps or None)
        finally:self.lock.release()

def offer_latest(channel,value):
    """Bounded result delivery; discard an older pending result if possible."""
    try:channel.put_nowait(value);return True
    except queue.Full:
        try:channel.get_nowait()
        except queue.Empty:return False
        try:channel.put_nowait(value);return True
        except queue.Full:return False

def letterbox(width,height,image_width,image_height):
    scale=min(width/image_width,height/image_height)
    w=image_width*scale;h=image_height*scale
    return (width-w)/2,(height-h)/2,w,h

def visible_point(point):
    return len(point)==3 and all(math.isfinite(v) for v in point) and 0<=point[0]<=1 and 0<=point[1]<=1 and point[2]>=.5
