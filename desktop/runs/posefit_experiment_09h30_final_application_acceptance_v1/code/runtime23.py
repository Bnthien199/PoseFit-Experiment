"""Automatic H23. Runtime receives observations, timestamps and model only."""
from features23 import Features,FEATURE_NAMES
import numpy as np,math

MODES=('H10','H22','CANDIDATE_A')

def forearm_support(r,lm,w,h,side):
    a=np.array([[lm[i].x,lm[i].y,lm[i].visibility] for i in (side,side+2,side+4)])
    if not np.isfinite(a).all() or not ((a[:,:2]>=0)&(a[:,:2]<=1)).all() or not ((a[:,2]>=.5)&(a[:,2]<=1)).all():return False
    s,e,wr=a[:,:2]*[w,h];angle=r.calculate_angle(s,e,wr)
    return bool(angle is not None and 70<=angle<=110 and e[1]>s[1] and wr[1]>=s[1])

class UprightSpecialist:
    def __init__(self,r,bundle):
        if tuple(bundle.get('feature_names',()))!=FEATURE_NAMES or bundle.get('feature_dim')!=18:raise ValueError('Specialist feature contract mismatch')
        if getattr(bundle['model'],'n_features_in_',None)!=18 or set(bundle['model'].classes_)!={'standing','squat'}:raise ValueError('Specialist class/dimension mismatch')
        self.r=r;self.bundle=bundle;self.model=bundle['model'];self.features=Features(r);self.prehold=r.PlankTimer();self.reset()
    def reset(self):
        self.features.reset();self.prehold.reset_motion();self.prob=None;self.inference_us=None;self.side=None
    def update(self,lm,world,w,h,stamp,us,label,tracker):
        f,info=self.features.update(lm,world,w,h,us);reason=info['reason'];sample=False
        if f is not None:
            pred=np.asarray(self.model.predict_proba(f[None,:])[0],dtype=float)
            if pred.shape!=(2,) or not np.isfinite(pred).all() or not np.isclose(pred.sum(),1):raise ValueError('Invalid binary probabilities')
            alpha=1. if self.inference_us is None else 1-math.exp(-(us-self.inference_us)/200000)
            self.prob=pred if self.prob is None else alpha*pred+(1-alpha)*self.prob;self.inference_us=us;sample=True
        elif reason!='CADENCE_HOLD':self.prob=None;self.inference_us=None
        j=list(self.model.classes_).index('standing');standing_prob=float(self.prob[j]) if self.prob is not None else None
        decision='standing' if standing_prob is not None and standing_prob>=.65 else 'squat' if self.prob is not None and 1-standing_prob>=.65 else 'Unknown'
        valid=bool(label in ('standing','squat','Unknown') and decision=='standing' and info.get('extension') and not info.get('recent_flexion') and tracker.squat.state!='DOWN')
        if valid:
            if self.side is not None and self.side!=info['side']:self.prehold.reset_motion()
            self.side=info['side']
        self.prehold.update(valid,stamp,info.get('signature') if valid else None)
        override=valid and self.prehold.active
        return ('standing' if override else label),dict(specialist_label=decision,specialist_standing_probability=standing_prob,specialist_reason=reason,specialist_sample=sample,extension=info.get('extension',False),recent_flexion=info.get('recent_flexion',False),standing_prehold_active=bool(self.prehold.active),standing_override=bool(override))

class Recognizer:
    def __init__(self,r,mode,bundle=None):
        if mode not in MODES:raise ValueError(mode)
        self.r=r;self.mode=mode;self.bundle=bundle;self.reset()
    def reset(self):
        r=self.r;self.t=r.Tracker();self.forearm_prehold=r.PlankTimer();self.forearm_side=None;self.last_us=None
        self.specialist=UprightSpecialist(r,self.bundle) if self.mode=='CANDIDATE_A' else None
    def suspend(self):
        self.t.reset_motion();self.forearm_prehold.reset_motion();self.forearm_side=None;self.last_us=None
        if self.specialist:self.specialist.reset()
    def update(self,lm,w,h,label,confidence,stamp,world=None):
        from clock_runtime.clock_contract import packet_us
        us=packet_us(stamp)
        if self.last_us is not None and us<=self.last_us:raise ValueError('Duplicate/regressing source timestamp')
        if self.last_us is not None and us-self.last_us>600000:
            self.forearm_prehold.reset_motion();self.forearm_side=None
            if self.specialist:self.specialist.reset()
        self.last_us=us;r=self.r;t=self.t;raw=label;body=r.geometry(lm,w,h,t.sides) if lm is not None else {};reason='FROZEN_MODEL'
        if self.mode!='H10':
            b=body.get('plank');valid=bool(b and b['posture'] and forearm_support(r,lm,w,h,b['side']))
            if valid:
                if self.forearm_side is not None and self.forearm_side!=b['side']:self.forearm_prehold.reset_motion()
                self.forearm_side=b['side']
            self.forearm_prehold.update(valid,stamp,b['signature'] if valid else None)
            if valid and self.forearm_prehold.active:label='plank';reason='H22_FOREARM_STABLE'
        diagnostics=dict(specialist_label='',specialist_standing_probability=None,specialist_reason='',specialist_sample=False,extension=False,recent_flexion=False,standing_prehold_active=False,standing_override=False)
        if self.specialist:
            label,diagnostics=self.specialist.update(lm,world,w,h,stamp,us,label,t)
            if diagnostics['standing_override']:reason='H23_UPRIGHT_SPECIALIST_STABLE'
        total=t.plank.total;before={n:(getattr(t,n).count,getattr(t,n).state,getattr(t,n).started) for n in ('squat','pushup')}
        display=t.update(body,label if lm else 'Unknown',stamp);credit=t.plank.total-total
        for n,(count,state,start) in before.items():
            if getattr(t,n).count>count:assert getattr(t,n).count==count+1 and state=='DOWN' and start is not None and us-packet_us(start)>=350000
        return dict(label=label,raw_model_label=raw,model_confidence=float(confidence),decision_reason=reason,tracker=display if lm else 'No Pose',squat=t.squat.count,pushup=t.pushup.count,plank_total=t.plank.total,squat_state=t.squat.state,pushup_state=t.pushup.state,plank_state=t.plank.state,valid_plank=bool(label=='plank' and body.get('plank') and body['plank']['posture']),credit=credit,body=body,**diagnostics)
