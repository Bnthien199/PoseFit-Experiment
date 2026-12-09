from boot23 import *
from runtime23 import Recognizer
import time,copy,joblib,numpy as np

def load_runtime():
    manifest=read(OUT/'models/RUNTIME_MANIFEST.json');path=OUT/'models/upright_runtime.joblib'
    if sha(path)!=manifest['sha256'] or sha(OUT/'code/features23.py')!=manifest['feature_implementation_sha256']:raise ValueError('Specialist runtime/model contract SHA mismatch')
    return joblib.load(path)

class VideoEngine:
    def __init__(self,loaded,mode,bundle):
        self.r=loaded.runtime;self.mode=mode;self.c=copy.copy(loaded.classifier);self.bundle=bundle
        self.pose=self.r.TimestampedPose(model_complexity=1,smooth_landmarks=True,enable_segmentation=False,min_detection_confidence=.6,min_tracking_confidence=.6)
        self.reset()
    def reset(self):self.pose.reset();self.c.reset();self.recognizer=Recognizer(self.r,self.mode,self.bundle)
    def suspend(self):self.pose.reset();self.c.reset();self.recognizer.suspend()
    def process(self,image,stamp):
        r=self.r;tick=time.perf_counter_ns()
        if image.shape[1]>640:image=r.cv2.resize(image,(640,round(image.shape[0]*640/image.shape[1])),interpolation=r.cv2.INTER_AREA)
        rgb=r.cv2.cvtColor(image,r.cv2.COLOR_BGR2RGB);rgb.flags.writeable=False;pose=self.pose.process(rgb,stamp);pose_ms=(time.perf_counter_ns()-tick)/1e6
        lm=pose.pose_landmarks.landmark if pose.pose_landmarks else None
        world=np.array([[p.x,p.y,p.z] for p in pose.pose_world_landmarks.landmark]) if pose.pose_world_landmarks else None
        tick=time.perf_counter_ns()
        if lm:label,conf=self.c.update(lm,stamp)
        else:self.c.reset();label,conf='No Pose',0.
        classifier_ms=(time.perf_counter_ns()-tick)/1e6;tick=time.perf_counter_ns()
        result=self.recognizer.update(lm,image.shape[1],image.shape[0],label,conf,stamp,world);measurement_ms=(time.perf_counter_ns()-tick)/1e6
        return image,lm,result,dict(pose_ms=pose_ms,classifier_ms=classifier_ms,recognition_measurement_ms=measurement_ms)
    def close(self):self.pose.close()
