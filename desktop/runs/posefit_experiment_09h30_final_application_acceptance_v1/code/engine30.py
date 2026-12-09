"""H24 Automatic byte-identical recognizer; software transport/presentation only."""
from common30 import *
from runtime24 import Recognizer
from app.frame_pipeline import FrameGate
from clock_runtime.clock_contract import packet_time,packet_us
from dataclasses import dataclass
import numpy as np
@dataclass(frozen=True)
class Packet:
 token:tuple
 source:str
 frame_index:int
 source_ns:int
 source_seconds:float
 rgb:object
 landmarks:tuple
 connections:tuple
 output:dict
 warnings:tuple
 reason_codes:tuple
 processing_ms:float
 completed:float
class Engine:
 def __init__(self,loaded,bundle):
  self.loaded=loaded;self.r=loaded.runtime;self.bundle=bundle;self.closed=False;self.pose=None
  try:self.pose=self.r.TimestampedPose(model_complexity=1,smooth_landmarks=True,enable_segmentation=False,min_detection_confidence=.6,min_tracking_confidence=.6);self.reset()
  except BaseException:
   if self.pose:self.pose.close()
   raise
 def reset(self):
  if self.closed:raise RuntimeError('Engine closed')
  self.pose.reset();self.c=copy.copy(self.loaded.classifier);self.c.reset();self.ai=Recognizer(self.r,'CANDIDATE_A',self.bundle);self.quality=self.r.QualityAnalyzer();self.gate=FrameGate();self.key=None
 def process(self,image,ns,key,index,token):
  if self.closed:raise RuntimeError('Engine closed')
  stamp=packet_time(int(ns)/1e9)
  if self.key is not None and key!=self.key:raise ValueError('Source changed without a clean engine reset')
  if not self.gate.accept(0,index,stamp,0):raise ValueError('Duplicate/regressing source frame or timestamp')
  self.key=key;start=time.perf_counter_ns();r=self.r
  if image.shape[1]>640:image=r.cv2.resize(image,(640,round(image.shape[0]*640/image.shape[1])),interpolation=r.cv2.INTER_AREA)
  rgb=r.cv2.cvtColor(image,r.cv2.COLOR_BGR2RGB);rgb.flags.writeable=False;pose=self.pose.process(rgb,stamp);lm=pose.pose_landmarks.landmark if pose.pose_landmarks else None;world=np.array([[p.x,p.y,p.z] for p in pose.pose_world_landmarks.landmark]) if pose.pose_world_landmarks else None
  if lm is not None:label,conf=self.c.update(lm,stamp)
  else:self.c.reset();label,conf='No Pose',0.
  out=self.ai.update(lm,image.shape[1],image.shape[0],label,conf,stamp,world);body=out.pop('body');out.pop('credit');timer=self.ai.t.plank;out.update(plank_current=timer.current,plank_best=timer.best,pose_present=lm is not None)
  quality=self.quality.analyze(lm,image.shape[1],image.shape[0],body,packet_us(stamp));points=tuple((float(p.x),float(p.y),float(p.visibility)) for p in lm) if lm is not None else ();end=time.perf_counter_ns();assert self.pose._last_source_timestamp_us==packet_us(stamp)
  return Packet(tuple(token),key,index,int(ns),float(stamp),rgb,points,tuple(r.mp.solutions.pose.POSE_CONNECTIONS),out,tuple(quality.warnings),tuple(quality.uncertainty_reason_codes),(end-start)/1e6,time.perf_counter())
 def close(self):
  if not self.closed:
   if self.pose is not None:self.pose.close()
   self.closed=True
