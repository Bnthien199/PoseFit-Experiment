import time,json
from pathlib import Path
from PySide6 import QtCore,QtGui,QtWidgets
from .ui_components import Preview,Stat,Metric,label
from .frame_pipeline import Source,PROFILES,percentiles
from .session import Session
from .performance import mode,ACTIVE_POLL_MS,IDLE_POLL_MS
from .messages_vi import public_error
from .camera_manager import Discovery

RUN=Path(__file__).resolve().parents[1]
DISPLAY={'standing':'Standing','squat':'Squat','pushup':'Push-up','plank':'Plank','Unknown':'Unknown','No Pose':'No Pose'}

class MainWindow(QtWidgets.QMainWindow):
    def __init__(self,replay='',log_dir=None):
        super().__init__();self.setWindowTitle('PoseFit Desktop · 09G.7 · PACKET_US_V2 release candidate');self.resize(1366,768);self.setMinimumSize(1080,660)
        self.session=Session(log_dir or RUN/'logs/desktop');self.discovery=Discovery(self.session.ctx);self.replay=replay;self.closing=False;self.last_status='';self.ui_fps=None;self.ui_age=None;self.render_records=[]
        central=QtWidgets.QWidget();self.setCentralWidget(central);outer=QtWidgets.QVBoxLayout(central);outer.setContentsMargins(24,18,24,18);outer.setSpacing(14)
        header=QtWidgets.QHBoxLayout();header.addWidget(label('P','brandMark'));header.addWidget(label('PoseFit','brand'));header.addWidget(label('DESKTOP  /  MOVE WITH CLARITY','eyebrow'));header.addStretch()
        self.connection=label('Camera disconnected','badge');self.session_badge=label('Idle','badge');header.addWidget(self.connection);header.addWidget(self.session_badge)
        settings=QtWidgets.QPushButton('Settings');settings.clicked.connect(self.settings);header.addWidget(settings);outer.addLayout(header)
        middle=QtWidgets.QHBoxLayout();middle.setSpacing(16);outer.addLayout(middle,1)
        video=QtWidgets.QFrame();video.setObjectName('card');vl=QtWidgets.QVBoxLayout(video);vl.setContentsMargins(14,12,14,12)
        top=QtWidgets.QHBoxLayout();top.addWidget(label('LIVE OBSERVATION' if not replay else 'RECORDED DEVELOPMENT REPLAY','eyebrow'));top.addStretch();self.age=label('No frame','muted');top.addWidget(self.age);vl.addLayout(top)
        self.preview=Preview();vl.addWidget(self.preview,1);self.preview.rendered.connect(self.painted);self.preview.installEventFilter(self)
        foot=QtWidgets.QHBoxLayout();self.activity=label('Ready when you are','activity');foot.addWidget(self.activity);foot.addStretch();self.confidence=label('EMA confidence  —','badge');foot.addWidget(self.confidence);vl.addLayout(foot)
        self.hint=label('Keep your whole movement in view. Confidence is not rep eligibility or form quality.','muted');self.hint.setWordWrap(True);vl.addWidget(self.hint);self.quality_notice=label('Landmark quality: chờ quan sát','muted');self.quality_notice.setWordWrap(True);vl.addWidget(self.quality_notice);middle.addWidget(video,1)
        right=QtWidgets.QVBoxLayout();right.setSpacing(12);right_widget=QtWidgets.QWidget();right_widget.setLayout(right);right_widget.setFixedWidth(296);middle.addWidget(right_widget)
        right.addWidget(label('SESSION PROGRESS','eyebrow'));pair=QtWidgets.QHBoxLayout();self.pushup=Stat('PUSH-UP');self.squat=Stat('SQUAT');pair.addWidget(self.pushup);pair.addWidget(self.squat);right.addLayout(pair)
        self.plank=Stat('PLANK CURRENT','—');right.addWidget(self.plank)
        times=QtWidgets.QFrame();times.setObjectName('card');tl=QtWidgets.QHBoxLayout(times);self.total=Metric('TOTAL HOLD');self.best=Metric('BEST HOLD');tl.addWidget(self.total);tl.addWidget(self.best);right.addWidget(times)
        self.track=label('Tracker activity  —','badge');self.track.setWordWrap(True);right.addWidget(self.track)
        self.trust=label('Live movement feedback\nComplete a full movement cycle\nFull-body framing required','muted');self.trust.setWordWrap(True);right.addWidget(self.trust);right.addStretch()
        perf=QtWidgets.QFrame();perf.setObjectName('card');grid=QtWidgets.QHBoxLayout(perf);grid.setContentsMargins(12,10,12,10)
        self.metrics={}
        for key,title in [('capture','CAPTURE FPS'),('process','PROCESS FPS'),('ui','UI FPS'),('latency','PROCESS p50 / p95'),('drop','DROPPED INPUTS'),('size','CAPTURE SIZE')]:
            self.metrics[key]=Metric(title);grid.addWidget(self.metrics[key])
        outer.addWidget(perf)
        self.notice=label('Choose a source. Device identity is based on index/backend unless independently verified.','notice');self.notice.setWordWrap(True);outer.addWidget(self.notice)
        self.recovery_notice=label('','notice');self.recovery_notice.setWordWrap(True);self.recovery_notice.hide();outer.addWidget(self.recovery_notice)
        controls=QtWidgets.QHBoxLayout();self.mode=QtWidgets.QComboBox();self.mode.addItems(['Laptop / USB','iPhone virtual webcam']);self.mode.setMinimumWidth(180);controls.addWidget(self.mode)
        self.sources=QtWidgets.QComboBox();self.sources.addItem('Manual source — not yet verified',None);self.sources.setMinimumWidth(260);controls.addWidget(self.sources,1)
        self.scan=QtWidgets.QPushButton('Find cameras');self.scan.clicked.connect(self.scan_sources);controls.addWidget(self.scan)
        self.backend=QtWidgets.QComboBox();self.backend.addItems(['DSHOW','MSMF']);controls.addWidget(self.backend)
        controls.addWidget(label('Index','muted'));self.index=QtWidgets.QSpinBox();self.index.setRange(0,63);controls.addWidget(self.index)
        self.profile=QtWidgets.QComboBox();self.profile.addItems(list(PROFILES));controls.addWidget(self.profile);outer.addLayout(controls)
        actions=QtWidgets.QHBoxLayout();self.start_button=QtWidgets.QPushButton('Start Camera');self.start_button.setObjectName('primary');self.start_button.clicked.connect(self.start);actions.addWidget(self.start_button)
        self.stop_button=QtWidgets.QPushButton('Stop Camera');self.stop_button.clicked.connect(self.stop);actions.addWidget(self.stop_button)
        self.switch_button=QtWidgets.QPushButton('Switch Camera');self.switch_button.clicked.connect(self.switch);actions.addWidget(self.switch_button)
        self.reset_button=QtWidgets.QPushButton('Reset Session');self.reset_button.clicked.connect(self.reset);actions.addWidget(self.reset_button)
        self.overlay=QtWidgets.QCheckBox('Show skeleton');self.overlay.setChecked(True);self.overlay.toggled.connect(self.set_overlay);actions.addWidget(self.overlay);actions.addStretch()
        exit_button=QtWidgets.QPushButton('Exit');exit_button.clicked.connect(self.close);actions.addWidget(exit_button);outer.addLayout(actions)
        self.sources.currentIndexChanged.connect(self.select_discovered)
        self.timer=QtCore.QTimer(self);self.timer.setTimerType(QtCore.Qt.PreciseTimer);self.timer.setInterval(8);self.timer.timeout.connect(self.tick);self.timer.start()
        self.setStyleSheet((Path(__file__).parent/'styles.qss').read_text('utf-8'));self.stop_button.setToolTip('Dừng phiên hoặc hủy tìm camera hiện tại.');self.sync_controls()
        for key,callback in [('R',self.reset),('Escape',self.stop),('Ctrl+Q',self.close)]:
            shortcut=QtGui.QShortcut(QtGui.QKeySequence(key),self);shortcut.activated.connect(callback)
    def selected(self):return Source(self.index.value(),self.backend.currentText(),self.mode.currentText(),self.replay)
    def select_discovered(self):
        item=self.sources.currentData()
        if item:self.index.setValue(item['index']);self.backend.setCurrentText(item['backend'])
    def start(self):
        if self.discovery.active:return
        try:self.clear('Initializing production pipeline…');self.session.start(self.selected(),self.profile.currentText());self.timer.setInterval(ACTIVE_POLL_MS)
        except Exception as exc:self.notice.setText(public_error(exc))
        self.sync_controls()
    def stop(self):
        searching=self.discovery.active or self.discovery.cleaning
        self.discovery.cancel();self.session.pending=None;self.session.stop()
        self.clear('Đang hủy tìm camera…' if searching else 'Đang dừng camera…')
        if searching:self.notice.setText('Đã hủy tìm camera. Có thể nhập backend/index thủ công rồi nhấn Start Camera.')
        self.sync_controls()
    def reset(self):
        if self.session.status!='Running':return
        self.session.reset();self.clear('Đã đặt lại phiên. Đang chờ quan sát mới…')
    def switch(self):
        self.session.switch(self.selected(),self.profile.currentText());self.clear('Switching source. Starting a clean session…');self.sync_controls()
    def clear(self,message):
        self.quality_notice.setText('Landmark quality: chờ quan sát')
        self.preview.clear(message);self.activity.setText('Waiting for observation');self.confidence.setText('EMA confidence  —');self.age.setText('No current frame');self.ui_fps=self.ui_age=None
        for stat in [self.pushup,self.squat,self.plank]:stat.value.setText('—');stat.state.setText('—')
        self.total.value.setText('—');self.best.value.setText('—');self.track.setText('Tracker activity  —')
        for metric in self.metrics.values():metric.value.setText('—')
    def set_overlay(self,value):self.preview.skeleton=value;self.preview.update()
    def failure_message(self):
        return 'Mô hình chưa sẵn sàng — camera chưa được mở' if self.session.error.startswith('MODEL_BUNDLE_INVALID') else 'Camera / processing error'
    def clear_invalid_observation(self):
        # A queued update/repaint can run after Reset/Stop without another tick.
        # Retain the existing labelled stale preview only while its lifecycle
        # is still current. No separate stopped-history preview exists here.
        if self.preview.packet is not None and not self.session.can_publish(self.preview.packet):
            self.clear(self.failure_message() if self.session.error else 'Waiting for current session observation')
    def eventFilter(self,watched,event):
        if watched is getattr(self,'preview',None) and event.type()==QtCore.QEvent.Paint:
            self.clear_invalid_observation()
        return super().eventFilter(watched,event)
    def scan_sources(self):
        if self.session.context:return
        self.discovery.start(self.backend.currentText());self.sources.clear();self.sources.addItem('Manual source — not yet verified',None);self.notice.setText('Checking indices 0–3 on selected backend. No camera identity inferred.');self.sync_controls()
    def sync_controls(self):
        desired=IDLE_POLL_MS if mode()=='SAFE' and self.session.context is None and not self.discovery.active and not self.discovery.cleaning else ACTIVE_POLL_MS
        if self.timer.interval()!=desired:self.timer.setInterval(desired)
        active=self.session.context is not None;stopping=self.session.status=='Stopping';busy=self.discovery.active or self.discovery.cleaning
        self.start_button.setEnabled(not active and not busy and not self.closing);self.stop_button.setEnabled((active and not stopping) or (busy and not self.closing));self.reset_button.setEnabled(self.session.status=='Running');self.switch_button.setEnabled(active and not stopping and not busy);self.scan.setEnabled(not active and not busy)
    def painted(self,fps,age):
        if not self.session.can_publish(self.preview.packet):
            self.clear_invalid_observation();return
        self.ui_fps=fps or None;self.ui_age=age
        if self.preview.packet:
            p=self.preview.packet;self.render_records.append(dict(generation=p.generation,sequence=p.sequence,painted=time.perf_counter(),capture=p.captured,age_ms=age,ui_fps=self.ui_fps))
            if len(self.render_records)>1800:del self.render_records[0]
    def tick(self):
        self.discovery.reap()
        if self.discovery.active:
            item=self.discovery.poll()
            if item and item['verified_preview']:self.sources.addItem(f"Index {item['index']} · {item['backend']} · {item['width']}×{item['height']} (preview verified)",item)
            if not self.discovery.active:
                self.notice.setText('Discovery complete. Select an indexed device or enter its index manually.');self.session.log('discovery',dict(results=self.discovery.results))
        result=self.session.poll()
        self.clear_invalid_observation()
        if self.session.can_publish(result):
            quality=getattr(result,'quality',None)
            self.activity.setToolTip('No Pose: chưa tìm thấy pose. Unknown: có tín hiệu nhưng chưa đạt ngưỡng nhãn. Nhãn hoạt động không phải kết luận tư thế đúng.')
            self.quality_notice.setToolTip('Cảnh báo quan sát: điều chỉnh khung hình, ánh sáng hoặc che khuất. Cảnh báo không tự đổi nhãn, confidence, count hay timer.')
            self.quality_notice.setText('Landmark quality: '+(' · '.join(quality.warnings) if quality and quality.warnings else 'không có cảnh báo từ các tín hiệu đã kiểm' if quality else 'diagnostics OFF / chưa có dữ liệu'))
            self.preview.set_packet(result);self.activity.setText(DISPLAY.get(result.label,result.label));self.confidence.setText('EMA confidence  '+('n/a' if result.label=='No Pose' else f'{result.confidence:.0%}'))
            self.pushup.value.setText(str(result.pushup));self.pushup.state.setText(result.pushup_state);self.squat.value.setText(str(result.squat));self.squat.state.setText(result.squat_state)
            self.plank.value.setText(f'{result.plank_current:.1f}s');self.plank.state.setText(result.plank_state);self.total.value.setText(f'{result.plank_total:.1f}s');self.best.value.setText(f'{result.plank_best:.1f}s');self.track.setText('Tracker activity  '+DISPLAY.get(result.activity,result.activity))
            self.hint.setText(result.hint);values=dict(result.timings)
            self.metrics['capture'].value.setText(self.fps(result.capture_fps));self.metrics['process'].value.setText(self.fps(result.process_fps));self.metrics['drop'].value.setText(str(result.dropped));self.metrics['size'].value.setText(f'{result.capture_size[0]} × {result.capture_size[1]}')
            p50,p95=percentiles([s['processing_ms'] for s in self.session.samples]);self.metrics['latency'].value.setText(f'{p50:.0f} / {p95:.0f} ms')
            self.metrics['latency'].setToolTip('Latest frame: '+', '.join(f'{k}: {v:.2f} ms' for k,v in values.items()))
        if self.session.last:
            age=time.perf_counter()-self.session.last.captured;stale=age>.75
            self.age.setText(f'{"STALE · last observation" if stale else "Frame age"}  {age*1000:.0f} ms')
            self.metrics['ui'].value.setText('—' if stale else self.fps(self.ui_fps))
            if stale:
                self.metrics['capture'].value.setText('—');self.metrics['process'].value.setText('—')
        if self.session.status!=self.last_status:
            self.last_status=self.session.status;self.session_badge.setText(self.session.status)
            self.connection.setText(self.session.source.key if self.session.status=='Running' else 'Camera disconnected')
            if self.session.status in ('Stopping','Stopped','Error'):self.clear('Phiên đã dừng. Nhấn Start Camera để bắt đầu phiên mới.' if not self.session.error else self.failure_message())
            self.notice.setText(self.session.error or ('Recorded replay. No live-camera or accuracy claim.' if self.replay else 'Keep all required joints visible. Camera identity is index/backend only; no iPhone identity is inferred.'))
        self.recovery_notice.setVisible(bool(self.session.error));self.notice.setVisible(not bool(self.session.error))
        if self.session.error:self.recovery_notice.setText(public_error(self.session.error))
        self.sync_controls()
        if self.closing and self.session.context is None and not self.discovery.cleaning:self.close()
    @staticmethod
    def fps(value):return '—' if value is None else f'{value:.1f}'
    def settings(self):
        QtWidgets.QMessageBox.information(self,'Session settings','BALANCED: request 1280×720 @ 30.\nLOW LATENCY: request 640×480 @ 30.\nQUALITY: request 1920×1080 @ 20.\n\nAll use the original full Pose model, 640px processing cap, MLP 0.65 confidence, 0.20s EMA and unchanged counters/clock. Settings apply on Start/Switch. 09G.7: active/discovery polling 8 ms; Idle SAFE 50 ms. ui_ms in legacy profiles is compatibility metadata, not active cadence. Requested rates are not measured FPS.\n\niPhone: start Camo Studio and Camo Camera, connect USB, then Find cameras and verify the preview. No phone-specific inference.\n\nR: reset · Esc: stop · Ctrl+Q: exit')
    def closeEvent(self,event):
        self.closing=True;self.discovery.cancel();self.session.pending=None
        if self.session.context:self.session.stop('window exit');self.clear('Closing workers…');event.ignore()
        elif self.discovery.cleaning:
            self.clear('Đang chờ tiến trình tìm camera kết thúc…');self.sync_controls();event.ignore()
        else:
            if getattr(self.preview,'_perf',None):self.preview._perf.save(self.session.log_dir or RUN/'logs','GUI_performance')
            if self.session.log_dir:(self.session.log_dir/'ui_render_samples.json').write_text(json.dumps(self.render_records,indent=2),encoding='utf-8')
            event.accept()
