import time,os
from .performance import mode,BoundedProfiler,profiled
from PySide6 import QtCore,QtGui,QtWidgets
from .frame_pipeline import letterbox,visible_point,Rate

class Preview(QtWidgets.QWidget):
    rendered=QtCore.Signal(float,float)
    def __init__(self):
        super().__init__();self._cache_enabled=mode()=='SAFE';self._perf=BoundedProfiler() if os.environ.get('POSEFIT_PERF_DIAGNOSTICS','')=='1' else None;self._cache_key=None;self._segments=();self._dots=();self._visible=();self.setMinimumSize(400,280);self.setSizePolicy(QtWidgets.QSizePolicy.Expanding,QtWidgets.QSizePolicy.Expanding)
        self.packet=None;self.image=None;self.skeleton=True;self.last_painted=None;self.message='Your next session starts here';self.rate=Rate()
    def clear(self,message='Camera stopped'):
        self._cache_key=None;self._segments=();self._dots=();self._visible=()
        self.packet=self.image=None;self.last_painted=None;self.rate=Rate();self.message=message;self.update()
    @profiled('QImage_handle_ms')
    def set_packet(self,packet):
        self._cache_key=None
        self._visible=tuple(visible_point(v) for v in packet.landmarks) if self._cache_enabled else ()
        self.packet=packet;rgb=packet.rgb;rgb.flags.writeable=False
        self.image=QtGui.QImage(rgb.data,rgb.shape[1],rgb.shape[0],rgb.strides[0],QtGui.QImage.Format_RGB888).copy();self.update()
    @profiled('Qt_paint_ms')
    def paintEvent(self,event):
        p=QtGui.QPainter(self);p.setRenderHint(QtGui.QPainter.Antialiasing);p.fillRect(self.rect(),QtGui.QColor('#07111e'))
        if self.packet is None:
            p.setPen(QtGui.QColor('#7a91aa'));p.setFont(QtGui.QFont('Segoe UI',15));p.drawText(self.rect(),QtCore.Qt.AlignCenter,self.message+('\n\nSelect a camera, then press Start Camera.' if self.message=='Your next session starts here' else ''));return
        packet=self.packet;x,y,w,h=letterbox(self.width(),self.height(),self.image.width(),self.image.height());rect=QtCore.QRectF(x,y,w,h)
        p.drawImage(rect,self.image)
        if self.skeleton and self._cache_enabled:
            cache_key=(packet.generation,packet.sequence,self.width(),self.height(),self.image.width(),self.image.height())
            if self._cache_key!=cache_key:
                points=[QtCore.QPointF(x+point[0]*w,y+point[1]*h) if good else None for point,good in zip(packet.landmarks,self._visible)]
                self._segments=tuple((points[a],points[b]) for a,b in packet.connections if a<len(points) and b<len(points) and points[a] is not None and points[b] is not None)
                self._dots=tuple(v for v in points if v is not None);self._cache_key=cache_key
            p.setPen(QtGui.QPen(QtGui.QColor('#3fe7dc'),2.2))
            for aa,bb in self._segments:p.drawLine(aa,bb)
            p.setBrush(QtGui.QColor('#ebffff'));p.setPen(QtCore.Qt.NoPen)
            for point in self._dots:p.drawEllipse(point,3.,3.)
        elif self.skeleton:
            p.setPen(QtGui.QPen(QtGui.QColor('#3fe7dc'),2.2))
            for a,b in packet.connections:
                if a<len(packet.landmarks) and b<len(packet.landmarks) and visible_point(packet.landmarks[a]) and visible_point(packet.landmarks[b]):
                    aa=packet.landmarks[a];bb=packet.landmarks[b];p.drawLine(QtCore.QPointF(x+aa[0]*w,y+aa[1]*h),QtCore.QPointF(x+bb[0]*w,y+bb[1]*h))
            p.setBrush(QtGui.QColor('#ebffff'));p.setPen(QtCore.Qt.NoPen)
            for point in packet.landmarks:
                if visible_point(point):p.drawEllipse(QtCore.QPointF(x+point[0]*w,y+point[1]*h),3.,3.)
        key=(packet.generation,packet.sequence)
        if key!=self.last_painted:
            self.last_painted=key;now=time.perf_counter();fps=self.rate.add(now);self.rendered.emit(fps or 0.,(now-packet.captured)*1000)

def label(text,kind=None):
    out=QtWidgets.QLabel(text)
    if kind:out.setObjectName(kind)
    return out

class Stat(QtWidgets.QFrame):
    def __init__(self,title,unit='REPS'):
        super().__init__();self.setObjectName('statCard');v=QtWidgets.QVBoxLayout(self);v.setContentsMargins(18,14,18,14)
        v.addWidget(label(title,'eyebrow'));self.value=label('—','statValue');v.addWidget(self.value);self.state=label(unit,'muted');v.addWidget(self.state)

class Metric(QtWidgets.QWidget):
    def __init__(self,title):
        super().__init__();v=QtWidgets.QVBoxLayout(self);v.setContentsMargins(8,2,8,2);v.setSpacing(3);v.addWidget(label(title,'eyebrow'));self.value=label('—','metricValue');v.addWidget(self.value)
