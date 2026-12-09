"""LANDMARK_QUALITY_V1: separate observable dimensions, never a classifier/counter gate."""
from dataclasses import dataclass,asdict
from pathlib import Path
import json,math
import numpy as np
QUALITY_CONTRACT='LANDMARK_QUALITY_V1'
VISIBILITY=0.5  # Same joint-usability boundary as approved geometry, not a calibrated score.
JOINTS={'standing':(11,23,25,27),'squat':(11,23,25,27),'pushup':(11,13,15,23),'plank':(11,13,23,25)}
FRAMING=(0,11,12,15,16,23,24,27,28,31,32)
LEG_JOINTS=(23,24,25,26,27,28)
MESSAGES={
 'POSE_UNAVAILABLE':'Chưa quan sát được pose; chưa xác định chất lượng landmark.',
 'INCOMPLETE_LANDMARKS':'Dữ liệu landmark chưa đầy đủ.',
 'NONFINITE_COORDINATES':'Tọa độ landmark không hợp lệ.',
 'LANDMARKS_OUT_OF_FRAME':'Một số landmark cơ thể nằm ngoài khung hình.',
 'LEG_LANDMARKS_UNOBSERVABLE':'Landmark chân chưa đủ rõ để quan sát đầy đủ.',
 'LOW_VISIBILITY':'Một số landmark có visibility thấp.',
 'INVALID_VISIBILITY':'Giá trị visibility không hợp lệ.',
 'TIMESTAMP_NONINCREASING':'Thời gian quan sát landmark không tăng.'}

@dataclass(frozen=True)
class QualityReport:
    contract:str
    pose_available:bool
    coordinate_complete:bool
    finite_xyz:bool
    body_in_frame:object
    full_body_observable:bool
    low_visibility_joint_ids:tuple
    invalid_visibility_joint_ids:tuple
    nonfinite_joint_ids:tuple
    out_of_frame_joint_ids:tuple
    required_joints_available:tuple
    usable_sides:tuple
    exercise_geometry_eligible:tuple
    uncertainty_reason_codes:tuple
    warnings:tuple
    observed_displacement_max:object
    sample_delta_us:object
    def to_dict(self):return asdict(self)

class QualityAnalyzer:
    def __init__(self):self.previous=None;self.previous_us=None
    def reset(self):self.previous=None;self.previous_us=None
    def analyze(self,landmarks,width,height,body=None,packet_us=None):
        """Body is the existing runtime geometry result; do not recompute or alter it."""
        available=landmarks is not None
        empty=lambda codes:QualityReport(QUALITY_CONTRACT,available,False,False,None,False,(),(),(),(),tuple((n,False) for n in JOINTS),tuple((n,()) for n in JOINTS),tuple((n,False) for n in JOINTS if n!='standing'),tuple(codes),tuple(MESSAGES[k] for k in codes),None,None)
        if landmarks is None:self.reset();return empty(['POSE_UNAVAILABLE'])
        try:
            a=np.asarray(landmarks,dtype=np.float64) if isinstance(landmarks,(np.ndarray,list,tuple)) and (len(landmarks)==0 or not hasattr(landmarks[0],'x')) else np.array([[p.x,p.y,p.z,p.visibility] for p in landmarks],dtype=np.float64)
        except (TypeError,ValueError,AttributeError):self.reset();return empty(['INCOMPLETE_LANDMARKS'])
        if a.shape!=(33,4):self.reset();return empty(['INCOMPLETE_LANDMARKS'])
        finite=np.isfinite(a[:,:3]).all(1);vfinite=np.isfinite(a[:,3]);vvalid=vfinite&(a[:,3]>=0)&(a[:,3]<=1);low=vvalid&(a[:,3]<VISIBILITY)
        xyfinite=np.isfinite(a[:,:2]).all(1);inside=xyfinite&(a[:,:2]>=0).all(1)&(a[:,:2]<=1).all(1);outside=xyfinite&~inside;usable=inside&vvalid&(a[:,3]>=VISIBILITY)
        # Geometry uses finiteX/Y/visibility. NonfiniteZ is a separate classifier-input quality dimension.
        sides=[];required=[]
        for name,left in JOINTS.items():
            good=tuple(side[0] for side in (left,tuple(i+1 for i in left)) if usable[list(side)].all())
            sides.append((name,good));required.append((name,bool(good)))
        geom=tuple((name,None if body is None else bool(body.get(name) is not None and body[name]['posture'])) for name in ('squat','pushup','plank'))
        body_in_frame=bool(inside[list(FRAMING)].all()) if xyfinite[list(FRAMING)].all() else None
        full=bool(usable[list(FRAMING)].all());codes=[]
        if not finite.all():codes.append('NONFINITE_COORDINATES')
        if not vvalid.all():codes.append('INVALID_VISIBILITY')
        if outside[list(FRAMING)].any():codes.append('LANDMARKS_OUT_OF_FRAME')
        if not usable[list(LEG_JOINTS)].all():codes.append('LEG_LANDMARKS_UNOBSERVABLE')
        elif low.any():codes.append('LOW_VISIBILITY')
        delta=None if self.previous_us is None or packet_us is None else packet_us-self.previous_us
        displacement=None
        if delta is not None and delta<=0:codes.append('TIMESTAMP_NONINCREASING')
        elif self.previous is not None and finite.all():displacement=float(np.linalg.norm(a[:,:2]-self.previous,axis=1).max())
        self.previous=a[:,:2].copy() if finite.all() else None;self.previous_us=packet_us
        return QualityReport(QUALITY_CONTRACT,True,True,bool(finite.all()),body_in_frame,full,tuple(np.flatnonzero(low).tolist()),tuple(np.flatnonzero(~vvalid).tolist()),tuple(np.flatnonzero(~finite).tolist()),tuple(np.flatnonzero(outside).tolist()),tuple(required),tuple(sides),geom,tuple(codes),tuple(MESSAGES[k] for k in codes[:2]),displacement,delta)

class QualityJournal:
    """Explicit opt-in JSONL, capped2MiB; one report, no image or participant identity."""
    def __init__(self,path,max_bytes=2*1024*1024):
        if not 1024<=max_bytes<=16*1024*1024:raise ValueError('Invalid quality log cap')
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True);self.file=self.path.open('x',encoding='utf-8',buffering=65536,newline='\n');self.max_bytes=max_bytes;self.bytes=0;self.dropped=0;self.errors=0
    def write(self,source,frame,packet_us,report):
        row=dict(source_token=source,frame=frame,packet_us=packet_us,quality=report.to_dict());line=json.dumps(row,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n';size=len(line.encode())
        if self.file is None or self.bytes+size>self.max_bytes:self.dropped+=1;return
        try:self.file.write(line);self.bytes+=size
        except OSError:self.errors+=1;self.close()
    def close(self):
        if self.file is not None:
            try:self.file.close()
            except OSError:self.errors+=1
            self.file=None
