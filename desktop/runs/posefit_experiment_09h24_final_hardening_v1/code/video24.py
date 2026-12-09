from boot24 import *
import boot23
boot23.OUT=OUT
os.environ['MPLCONFIGDIR']=str(OUT/'cache/matplotlib')
from source23 import Source
from video23 import VideoEngine as H23VideoEngine
from runtime24 import Recognizer
from runtime23 import Recognizer as H23Recognizer
import copy

class VideoEngine(H23VideoEngine):
    def reset(self):
        self.pose.reset();self.c.reset()
        self.recognizer=H23Recognizer(self.r,'CANDIDATE_A',self.bundle) if self.mode=='H23' else Recognizer(self.r,self.mode,self.bundle)

class Controls:
    """Controls cancel evidence at pause/resume and mode boundaries."""
    def __init__(self,engine):self.engine=engine;self.paused=False;self.generation=0
    def pause(self):self.engine.suspend();self.paused=True
    def resume(self):self.engine.suspend();self.paused=False
    def reset(self):self.engine.reset();self.generation+=1
    def switch(self,mode):
        if mode not in ('CANDIDATE_A','H10','H23'):raise ValueError('Automatic H24, H23 or H10 only')
        self.engine.mode=mode;self.reset()
