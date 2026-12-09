"""Isolated Qt Automatic H24 candidate;no model/GT/algorithm modifications."""
from common30 import *
from worker30 import Worker
from PySide6 import QtCore,QtGui,QtWidgets
from app.frame_pipeline import visible_point
class Window(QtWidgets.QMainWindow):
 accepted=QtCore.Signal(object)
 def __init__(self,loaded,bundle):
  super().__init__();self.loaded=loaded;self.bundle=bundle;self.worker=None;self.active_token=None;self.session_number=0;self.last_sequence=-1;self.closing=False;self.latest=None;self.rendered=0;self.render_ms=[];self.receipts=[];self.pending=None;self.reference_lookup=None
  self.setWindowTitle('PoseFit H30 candidate | Automatic H24 | NOT PROMOTED');self.resize(1280,880)
  root=QtWidgets.QWidget();self.setCentralWidget(root);layout=QtWidgets.QVBoxLayout(root)
  title=QtWidgets.QLabel('POSEFIT  |  AUTOMATIC H24  |  H30 SOFTWARE CANDIDATE');title.setStyleSheet('font-size:22px;font-weight:600;padding:8px;background:#17385b;color:white');layout.addWidget(title)
  self.version=QtWidgets.QLabel('Frozen H10 MLP + H23 upright specialist + H24 single-settle timer | no new model');layout.addWidget(self.version)
  self.limit_notice=QtWidgets.QLabel('PROTOTYPE: AI may be wrong. Counts and timer are not validated for accurate exercise measurement.');self.limit_notice.setWordWrap(True);layout.addWidget(self.limit_notice)
  controls=QtWidgets.QHBoxLayout();layout.addLayout(controls);self.sources=QtWidgets.QComboBox();self.sources.addItem('Webcam',None)
  for p in rows(BASE/'reference/DEMO_PLAN.csv'):self.sources.addItem(p['scenario']+' | recorded development RGB',p['recording_id'])
  self.sources.setCurrentIndex(1);controls.addWidget(self.sources,1);self.backend=QtWidgets.QComboBox();self.backend.addItems(['DSHOW','MSMF']);controls.addWidget(self.backend);self.index=QtWidgets.QSpinBox();self.index.setRange(0,63);controls.addWidget(self.index)
  self.start=QtWidgets.QPushButton('Start');self.stop=QtWidgets.QPushButton('Stop');self.reset=QtWidgets.QPushButton('Reset');self.overlay=QtWidgets.QCheckBox('Skeleton');self.overlay.setChecked(True)
  for b in [self.start,self.stop,self.reset,self.overlay]:controls.addWidget(b)
  self.image=QtWidgets.QLabel('Choose source, then Start');self.image.setAlignment(QtCore.Qt.AlignCenter);self.image.setMinimumSize(640,420);self.image.setStyleSheet('background:#111827;color:#d1d5db');layout.addWidget(self.image,1)
  self.ai=QtWidgets.QLabel();self.stats=QtWidgets.QLabel();self.timer=QtWidgets.QLabel();self.clock=QtWidgets.QLabel();self.warning=QtWidgets.QLabel();self.reference=QtWidgets.QLabel();self.status=QtWidgets.QLabel()
  for label in [self.ai,self.stats,self.timer,self.clock,self.warning,self.reference,self.status]:label.setWordWrap(True);layout.addWidget(label)
  for label in [self.ai,self.stats,self.timer]:label.setStyleSheet('font-size:18px;font-weight:600')
  self.clear();self.start.clicked.connect(self.begin);self.stop.clicked.connect(self.halt);self.reset.clicked.connect(self.request_reset);self.sources.currentIndexChanged.connect(self.source_changed);self.backend.currentTextChanged.connect(self.source_changed);self.index.valueChanged.connect(self.source_changed);self.overlay.toggled.connect(self.redraw)
  for key,fn in [('R',self.request_reset),('Escape',self.halt),('Ctrl+Q',self.close)]:QtGui.QShortcut(QtGui.QKeySequence(key),self,activated=fn)
  self.sync()
 def selected(self):return dict(recording=self.sources.currentData(),backend=self.backend.currentText(),index=self.index.value())
 def clear(self):
  self.latest=None;self.last_sequence=-1;self.image.clear();self.image.setText('Waiting for current observation');self.ai.setText('AI: — | primary EMA confidence: —');self.stats.setText('Squat: 0 | Push-up: 0');self.timer.setText('Plank current / total / best: 0.000 / 0.000 / 0.000 s');self.clock.setText('Source: — | frame: — | timestamp: —');self.warning.setText('No current observation');self.reference.setText('GT: unavailable for live sessions; human references are never inference inputs');self.status.setText('Ready | source/mode choices never assign an AI activity label')
 def sync(self):
  running=self.worker is not None;self.start.setEnabled(not running and not self.closing);self.stop.setEnabled(running);self.reset.setEnabled(running)
 def begin(self,checked=False,spec=None,limit=0,pace=True):
  if self.worker is not None:return False
  spec=dict(spec or self.selected());choice=self.sources.findData(spec.get('recording'))
  if choice<0:raise ValueError('Unknown pinned recording source')
  # Keep controls truthful when switching through the programmatic source API.
  blockers=[QtCore.QSignalBlocker(x) for x in (self.sources,self.backend,self.index)]
  self.sources.setCurrentIndex(choice);self.backend.setCurrentText(spec.get('backend','DSHOW'));self.index.setValue(spec.get('index',0));del blockers
  self.clear();self.session_number+=1;self.active_token=(self.session_number,0);self.worker=Worker(self.loaded,self.bundle,spec,self.session_number,limit,pace);self.worker.packet.connect(self.render);self.worker.complete.connect(self.finished);self.status.setText('Opening source and frozen H24 pipeline…');self.worker.start();self.sync();return True
 def halt(self):
  self.pending=None;self.active_token=None
  if self.worker:self.worker.halt()
  self.clear();self.status.setText('Stopping; pending old packets are rejected');self.sync()
 def request_reset(self):
  if self.worker:self.active_token=self.worker.request_reset()
  self.clear();self.status.setText('Reset requested; old revision packets rejected immediately')
 def source_changed(self):self.halt()
 def switch_to(self,spec,limit=0,pace=True):
  self.halt()
  if self.worker:self.pending=(dict(spec),limit,pace)
  else:self.begin(spec=spec,limit=limit,pace=pace)
 def valid(self,p):return self.worker is not None and not self.worker.stopping.is_set() and p.token==self.active_token and p.token==self.worker.current_token() and p.frame_index>self.last_sequence
 def render(self,p):
  worker=self.worker
  try:
   if not self.valid(p):return
   start=time.perf_counter_ns();self.latest=p;self.last_sequence=p.frame_index;self.redraw();o=p.output;self.ai.setText(f'AI: {o["label"]} | primary EMA: {o["raw_model_label"]} ({o["model_confidence"]:.1%})');self.stats.setText(f'Squat: {o["squat"]} ({o["squat_state"]}) | Push-up: {o["pushup"]} ({o["pushup_state"]})');self.timer.setText(f'Plank current / total / best: {o["plank_current"]:.3f} / {o["plank_total"]:.3f} / {o["plank_best"]:.3f} s | {o["plank_state"]}');self.clock.setText(f'{p.source} | frame {p.frame_index} | source {p.source_seconds:.6f} s | session/revision {p.token}');self.warning.setText(' | '.join(p.warnings) or 'No checked quality warning; not confirmation of valid exercise');self.status.setText(f'Automatic H24 | {o["decision_reason"]} | processing {p.processing_ms:.1f} ms')
   if self.reference_lookup:self.reference.setText(self.reference_lookup(p))
   self.rendered+=1;self.render_ms.append((time.perf_counter_ns()-start)/1e6);self.accepted.emit(p)
  finally:
   if worker:worker.ack.set()
 def redraw(self):
  p=self.latest
  if p is None:return
  rgb=p.rgb;h,w=rgb.shape[:2];im=QtGui.QImage(rgb.data,w,h,rgb.strides[0],QtGui.QImage.Format_RGB888).copy();pix=QtGui.QPixmap.fromImage(im)
  if self.overlay.isChecked():
   painter=QtGui.QPainter(pix);painter.setPen(QtGui.QPen(QtGui.QColor('#22d3ee'),2))
   for i,j in p.connections:
    if i<len(p.landmarks) and j<len(p.landmarks) and visible_point(p.landmarks[i]) and visible_point(p.landmarks[j]):a,b=p.landmarks[i],p.landmarks[j];painter.drawLine(QtCore.QPointF(a[0]*w,a[1]*h),QtCore.QPointF(b[0]*w,b[1]*h))
   painter.end()
  self.image.setPixmap(pix.scaled(self.image.size(),QtCore.Qt.KeepAspectRatio,QtCore.Qt.SmoothTransformation))
 def finished(self,receipt):
  worker=self.worker
  if worker and receipt['session']==worker.session:
   if not worker.wait(5000):self.status.setText('Worker shutdown timeout');return
   self.receipts.append(receipt);self.worker=None;worker.deleteLater();self.status.setText(('ERROR: '+receipt['error']) if receipt['error'] else f'Source closed; {receipt["frames"]} frames. Final displayed values are stopped history.');self.active_token=None;self.sync()
   if self.pending:
    spec,limit,pace=self.pending;self.pending=None;self.begin(spec=spec,limit=limit,pace=pace)
   elif self.closing:self.close()
 def closeEvent(self,event):
  self.closing=True;self.pending=None
  if self.worker:self.halt();event.ignore()
  else:event.accept()
