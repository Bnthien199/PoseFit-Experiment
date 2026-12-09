"""Single-settle forearm handoff. H23 classification and rep thresholds unchanged."""
from runtime23 import Recognizer as H23Recognizer,forearm_support
from clock_runtime.clock_contract import packet_us
import numpy as np

class Recognizer(H23Recognizer):
    def reset(self):
        super().reset()
        original=self.t
        owner=self
        class EvidenceTracker(type(original)):
            def __init__(self):
                self.previous_forearm_active=False
                self.handoff=False
                super().__init__()
            def reset_motion(self):
                self.previous_forearm_active=False
                self.handoff=False
                super().reset_motion()
            def update(self,body,label,stamp):
                pre=owner.forearm_prehold;b=(body or {}).get('plank')
                active=bool(pre.active and label=='plank' and b and b['posture'])
                self.handoff=False
                if active and not self.previous_forearm_active and not self.plank.active:
                    # Both timers consume the exact same eight-coordinate signature.
                    # Transfer qualification only, never total/current/best or active.
                    signature=np.asarray(b['signature'])
                    qualified=(pre.stable_since is not None and pre.last_tick==stamp
                        and packet_us(stamp)-packet_us(pre.stable_since)>=1000000
                        and pre.anchor is not None and np.isfinite(signature).all()
                        and np.max(np.abs(signature-pre.anchor))<=.035)
                    if qualified and (self.plank.stable_since is None or self.plank.stable_since>pre.stable_since):
                        self.plank.anchor=pre.anchor.copy()
                        self.plank.stable_since=pre.stable_since
                        self.handoff=True
                result=super().update(body,label,stamp)
                self.previous_forearm_active=active
                return result
        self.t=EvidenceTracker()
    def update(self,*args,**kwargs):
        out=super().update(*args,**kwargs)
        out['stability_handoff']=self.t.handoff
        out['forearm_prehold_active']=bool(self.forearm_prehold.active)
        return out
