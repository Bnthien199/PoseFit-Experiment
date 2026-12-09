"""Offline pixels -> frozen Pose/model -> selected H22 measurement. Never camera."""
from boot23 import *
from runtime23 import *
from data23 import landmarks
import argparse,time,uuid
from clock_runtime.clock_contract import packet_time

class Source:
    def __init__(self,recording=None,video=None,timestamps=None,allow_unscored=False):
        import cv2
        self.reader=None;self.i=0;self.previous=None;self.first=None
        if recording:
            cat=common_module().ev.review.Catalog()
            ctx=cat.context(recording)
            if not allow_unscored:recording_context(recording)
            self.reader=common_module().ev.review.VideoSource(cat);self.reader.open(recording)
            self.ns=common_module().ev.review.source_times(ctx);self.cap=self.reader.cap
        else:
            if not video:raise ValueError('Provide an offline recording ID or video')
            self.ns=None
            if timestamps:
                rr=rows(timestamps);assert all(int(x['frame_index'])==i for i,x in enumerate(rr));self.ns=[int(x['capture_ns']) for x in rr]
            self.cap=cv2.VideoCapture(str(Path(video).resolve()),cv2.CAP_FFMPEG)
            if not self.cap.isOpened():raise ValueError('Cannot open video')
        if self.ns is not None:
            us=[round((n-self.ns[0])/1000) for n in self.ns]
            if not us or any(b<=a for a,b in zip(us,us[1:])):raise ValueError('Source clock must increase at packet-us resolution')
    def next(self):
        import cv2
        if self.ns is not None and self.i>=len(self.ns):
            if self.cap.read()[0]:raise ValueError('Video longer than source clock')
            return None
        if self.reader:image=self.reader.seek(self.i);ok=True
        else:ok,image=self.cap.read()
        if not ok:
            if self.ns is not None:raise ValueError('Video shorter than source clock')
            return None
        if self.ns is not None:stamp=packet_time((self.ns[self.i]-self.ns[0])/1e9)
        else:
            ms=float(self.cap.get(cv2.CAP_PROP_POS_MSEC))
            if not math.isfinite(ms) or ms<0 or (self.previous is not None and ms<=self.previous):raise ValueError('No increasing decoder PTS; provide --timestamps CSV. FPS is not a clock reference.')
            self.previous=ms
            if self.first is None:self.first=ms
            stamp=packet_time((ms-self.first)/1000)
        i=self.i;self.i+=1;return i,image,stamp
    def close(self):
        if self.reader:self.reader.close()
        else:self.cap.release()

