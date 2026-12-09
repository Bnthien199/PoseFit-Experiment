"""Causal geometry features, no annotation, activity selection or source ID."""
import numpy as np,math
from collections import deque

FEATURE_NAMES=('knee_cos_2d','hip_cos_2d','knee_cos_world','hip_cos_world','torso_tilt','thigh_vertical','shin_vertical','thigh_torso_ratio','shin_torso_ratio','hip_ankle_vertical_torso','knee_ankle_vertical_torso','torso_world_tilt','knee_range_1s','hip_range_1s','height_range_1s','knee_slope_1s','hip_slope_1s','height_slope_1s')

def cosine(a,b,c):
    u=np.asarray(a)-np.asarray(b);v=np.asarray(c)-np.asarray(b);den=np.linalg.norm(u)*np.linalg.norm(v)
    return None if not np.isfinite(den) or den<1e-8 else float(np.clip(u.dot(v)/den,-1,1))

class Features:
    def __init__(self,r):self.r=r;self.reset()
    def reset(self):
        self.side=None;self.history=deque();self.last_us=None;self.sample_us=None;self.last_flexion=None;self.flexion_since=None
    def update(self,lm,world,w,h,us):
        if self.last_us is not None and us<=self.last_us:raise ValueError('Feature timestamps must increase')
        if lm is None or (self.last_us is not None and us-self.last_us>600000):self.reset()
        self.last_us=us
        # Bound the causal window even between 100ms inference samples.
        while self.history and us-self.history[0][0]>1000000:self.history.popleft()
        if lm is None:return None,dict(reason='NO_POSE',sample=False)
        body=self.r.geometry(lm,w,h,{'squat':self.side} if self.side else {})['squat']
        if body is None or not body['posture']:
            self.history.clear();self.sample_us=None;self.flexion_since=None
            return None,dict(reason='UPRIGHT_CHAIN_UNAVAILABLE',sample=False)
        side=body['side']
        if self.side is not None and side!=self.side:
            self.history.clear();self.sample_us=None;self.flexion_since=None;self.last_flexion=None
        self.side=side;ids=(side,side+12,side+14,side+16)
        s,hip,knee,ankle=np.array([[lm[i].x*w,lm[i].y*h] for i in ids])
        if world is None or np.asarray(world).shape not in ((33,3),(33,4)) or not np.isfinite(np.asarray(world)[list(ids),:3]).all():
            self.history.clear();self.sample_us=None
            return None,dict(reason='WORLD_CHAIN_UNAVAILABLE',sample=False)
        ws,wh,wk,wa=np.asarray(world)[list(ids),:3]
        cs=(cosine(hip,knee,ankle),cosine(s,hip,knee),cosine(wh,wk,wa),cosine(ws,wh,wk))
        if any(x is None for x in cs):return None,dict(reason='DEGENERATE_ANGLE',sample=False)
        a2=float(body['angle']);a3=math.degrees(math.acos(cs[2]));hip3=math.degrees(math.acos(cs[3]))
        flexed=a2<110 or a3<110
        if flexed:
            if self.flexion_since is None:self.flexion_since=us
            if us-self.flexion_since>=100000:self.last_flexion=us
        else:self.flexion_since=None
        protected=self.last_flexion is not None and us-self.last_flexion<=10000000
        info=dict(reason='CADENCE_HOLD',sample=False,side=side,knee2=a2,knee3=a3,hip3=hip3,recent_flexion=protected,extension=bool(a2>150 and a3>150 and hip3>=155),signature=np.array([[lm[i].x,lm[i].y] for i in ids]).flatten())
        if self.sample_us is not None and us-self.sample_us<100000:return None,info
        self.sample_us=us;torso=np.linalg.norm(s-hip);thigh=np.linalg.norm(hip-knee);shin=np.linalg.norm(knee-ankle);wt=np.linalg.norm(ws-wh)
        if min(torso,thigh,shin)<1e-6 or wt<1e-6:return None,{**info,'reason':'DEGENERATE_LENGTH'}
        height=(ankle[1]-hip[1])/torso
        self.history.append((us,a2,math.degrees(math.acos(cs[1])),height))
        while self.history and us-self.history[0][0]>1000000:self.history.popleft()
        info['sample']=True
        if len(self.history)<3 or us-self.history[0][0]<200000:return None,{**info,'reason':'TEMPORAL_WARMUP'}
        hist=np.array(self.history,dtype=float);ts=(hist[:,0]-hist[-1,0])/1e6;center=ts-ts.mean();den=float(center.dot(center));vals=hist[:,1:];slopes=center@vals/den
        static=np.array([*cs,math.degrees(math.atan2(abs(s[0]-hip[0]),abs(s[1]-hip[1])))/90,(knee[1]-hip[1])/thigh,(ankle[1]-knee[1])/shin,thigh/torso,shin/torso,height,(ankle[1]-knee[1])/torso,math.hypot(*(ws-wh)[[0,2]])/wt])
        f=np.r_[static,np.ptp(vals,axis=0)/np.array([180,180,1]),slopes/np.array([180,180,1])].astype(np.float32)
        if f.shape!=(18,) or not np.isfinite(f).all():raise ValueError('Invalid specialist feature contract')
        return f,{**info,'reason':'FEATURE_READY'}
