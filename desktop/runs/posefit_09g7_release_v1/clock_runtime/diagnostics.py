"""Observational hooks only. No image storage, clock/wall-time dependence or FSM writes."""
from collections import Counter,deque
from functools import wraps
from pathlib import Path
from weakref import WeakKeyDictionary
import hashlib,json,math
from .clock_contract import packet_us,CLOCK_CONTRACT

POLICIES=('P0','P1')
DEFAULT_POLICY='P0'
_bindings=WeakKeyDictionary()

def _clean(v):
    if hasattr(v,'tolist'):return _clean(v.tolist())
    if isinstance(v,float) and not math.isfinite(v):return None
    if isinstance(v,dict):return {str(k):_clean(x) for k,x in v.items()}
    if isinstance(v,(list,tuple)):return [_clean(x) for x in v]
    return v

def snapshot(c):
    return {k:getattr(c,k,None) for k in ('state','candidate','candidate_since','started','last_sample','count')}

def source_token(value):return hashlib.sha256(str(value).encode()).hexdigest()[:24]

def trace_reason(owner,code,**details):
    binding=_bindings.get(owner)
    if binding:
        rec,name=binding;rec.notes[name]=(code,details)

def traced(kind):
    def decorate(fn):
        @wraps(fn)
        def call(self,*args,**kwargs):
            binding=_bindings.get(self)
            if not binding:return fn(self,*args,**kwargs)
            rec,name=binding
            if name=='tracker':
                if kind=='reset':
                    previous=rec.reset_reason;rec.reset_reason=rec.notes.pop(name,('USER_RESET',{}))
                    try:return fn(self,*args,**kwargs)
                    finally:rec.reset_reason=previous
                return fn(self,*args,**kwargs)
            before=snapshot(self);reason=rec.notes.pop(name,None)
            result=fn(self,*args,**kwargs)
            try:rec.observe(name,kind,before,snapshot(self),reason,args,kwargs,self)
            except Exception as exc:rec.errors+=1;rec.last_error=type(exc).__name__
            return result
        return call
    return decorate

class TraceRecorder:
    """Fixed ring and capped optional JSONL. Trace failures never change an FSM decision."""
    def __init__(self,path=None,capacity=1024,max_bytes=8*1024*1024):
        if not 1<=capacity<=8192 or not 1024<=max_bytes<=256*1024*1024:raise ValueError('Trace bounds invalid')
        self.events=deque(maxlen=capacity);self.totals=Counter();self.notes={};self.context={};self.reset_reason=None
        self.sequence=0;self.cycles=Counter();self.active={};self.errors=0;self.last_error=None
        self.bytes=0;self.file_dropped=0;self.evicted=0;self.max_bytes=max_bytes;self.file=None;self.closed=False
        if path is not None:
            p=Path(path);p.parent.mkdir(parents=True,exist_ok=True);self.file=p.open('x',encoding='utf-8',buffering=65536,newline='\n')
    def bind(self,t):
        _bindings[t]=(self,'tracker')
        for name in ('squat','pushup'):_bindings[getattr(t,name)]=(self,name)
        return t
    def frame(self,source,frame,now,label,confidence=None,body=None,sides=None,pose_present=None,**extra):
        try:stamp=packet_us(now)
        except (TypeError,ValueError):stamp=None
        self.context=_clean(dict(source_id=source,frame=frame,packet_us=stamp,clock_contract=CLOCK_CONTRACT,policy='P1',label=label,confidence=confidence,body=body or {},sides=sides or {},pose_present=pose_present,**extra))
    def emit(self,event):
        self.sequence+=1;event=_clean(dict(schema_version=1,event_id=self.sequence,**event))
        if len(self.events)==self.events.maxlen:self.evicted+=1
        self.events.append(event);self.totals[event['reason']]+=1
        if self.file is not None:
            line=json.dumps(event,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n';size=len(line.encode('utf-8'))
            if self.bytes+size>self.max_bytes:self.file_dropped+=1;return
            try:self.file.write(line);self.bytes+=size
            except OSError as exc:self.errors+=1;self.last_error=type(exc).__name__;self.file.close();self.file=None
    def observe(self,name,kind,before,after,reason,args,kwargs,counter):
        ctx=self.context;now=ctx.get('packet_us');joint=ctx.get('body',{}).get(name)
        if now is None and kind=='update' and len(args)>1:
            try:now=packet_us(args[1])
            except (TypeError,ValueError):pass
        duration=lambda value:None if now is None or value is None else now-packet_us(value)
        gap=duration(before['last_sample']);dwell=duration(after['candidate_since']) if after['candidate'] else None
        codes=[];details={};cancelled=False
        if kind=='reset':
            reason=reason or self.reset_reason or ('UNSPECIFIED_RESET',{})
            codes=[reason[0]];details=reason[1];cancelled=before['state']=='DOWN'
        elif kind=='pause':
            reason=reason or ('INVALID_ANGLE',{})
            codes=[reason[0]];details=reason[1]
        else:
            if after['count']>before['count']:codes.append('REP_COMPLETED')
            if after['state']!=before['state'] and after['state'] in ('UP','DOWN'):codes.append('ENTER_'+after['state'])
            if not codes:
                if after['candidate'] is None:codes=['ANGLE_BAND']
                elif dwell is not None and dwell<100000:codes=['DWELL_PENDING']
                elif after['candidate']=='DOWN' and before['state']=='UP' and not kwargs.get('can_start',True):codes=['LABEL_START_REJECTED']
                elif after['candidate']=='UP' and before['state']=='DOWN' and duration(before['started']) is not None and duration(before['started'])<350000:codes=['MIN_CYCLE_PENDING']
                else:codes=['STATE_RETAINED']
        for code in codes:
            if code=='GEOMETRY_UNAVAILABLE':
                if ctx.get('pose_present') is False:code='POSE_MISSING'
                elif ctx.get('sides',{}).get(name) and not any(s['usable'] for s in ctx['sides'][name].values()):code='VISIBILITY_REJECTED'
            if code=='ENTER_DOWN':self.cycles[name]+=1;self.active[name]=f"{ctx.get('source_id','unknown')}:{name}:{self.cycles[name]}"
            cycle=self.active.get(name)
            payload=dict(source_id=ctx.get('source_id'),frame=ctx.get('frame'),packet_us=now,clock_contract=CLOCK_CONTRACT,policy='P1',exercise=name,classifier_label=ctx.get('label'),classifier_confidence=ctx.get('confidence'),geometry_available=joint is not None,selected_side=joint.get('side') if joint else None,both_sides=ctx.get('sides',{}).get(name),previous=before,new=after,reason=code,action=kind.upper(),cancelled_pending=cancelled,incomplete_state_cancelled=cancelled,dwell_us=dwell,gap_us=gap,cycle_elapsed_us=duration(before['started']),eligibility=dict(posture=joint.get('posture') if joint else None,can_start=kwargs.get('can_start') if kind=='update' else None,pose_present=ctx.get('pose_present')),software_cycle_id=cycle,details=details)
            self.emit(payload)
        if cancelled or 'REP_COMPLETED' in codes:self.active.pop(name,None)
    def lifecycle(self,t,reason):
        for name in ('squat','pushup'):
            before=snapshot(getattr(t,name));self.emit(dict(source_id=self.context.get('source_id'),frame=self.context.get('frame'),packet_us=self.context.get('packet_us'),clock_contract=CLOCK_CONTRACT,policy='P1',exercise=name,reason=reason,action='DISCARD',previous=before,new=None,cancelled_pending=before['state']=='DOWN',software_cycle_id=self.active.get(name),physical_completion=None))
        self.active.clear()
    def close(self):
        if self.file is not None:
            try:self.file.close()
            except OSError as exc:self.errors+=1;self.last_error=type(exc).__name__
            self.file=None
        self.closed=True
    def stats(self):return dict(total_events=self.sequence,reason_counts=dict(self.totals),retained=len(self.events),evicted=self.evicted,file_bytes=self.bytes,file_dropped=self.file_dropped,errors=self.errors,last_error=self.last_error,closed=self.closed)

def side_observations(lm,width,height,angle_fn):
    """Same coordinate/visibility eligibility as geometry; unselected angles valid only if usable."""
    import numpy as np
    out={}
    if lm is None:return out
    for name,left in [('squat',(11,23,25,27)),('pushup',(11,13,15,23))]:
        out[name]={}
        for ids in (left,tuple(i+1 for i in left)):
            pp=[lm[i] for i in ids];valid=[bool(np.isfinite([p.x,p.y,p.visibility]).all() and 0<=p.x<=1 and 0<=p.y<=1 and 0<=p.visibility<=1) for p in pp]
            score=min(p.visibility if ok else 0 for p,ok in zip(pp,valid));xy=[np.array([p.x*width,p.y*height]) for p in pp];usable=score>=.5
            angle=angle_fn(*(xy[1:] if name=='squat' else xy[:3])) if usable else None
            out[name][str(ids[0])]=dict(joints=list(ids),visibility=[p.visibility for p in pp],in_range=valid,usable=usable,score=score,angle=angle)
    return _clean(out)
