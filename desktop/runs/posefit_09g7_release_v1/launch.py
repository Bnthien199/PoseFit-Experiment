"""09G.7 launch: explicit candidate modules, referenced approved bundle, no camera until Start."""
import os,sys,json,multiprocessing,uuid
from pathlib import Path
RELEASE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True;sys.path.insert(0,str(RELEASE))
os.environ.setdefault('PYTHONDONTWRITEBYTECODE','1');os.environ.setdefault('TF_CPP_MIN_LOG_LEVEL','2')
os.environ['MPLCONFIGDIR']=str(RELEASE/'cache/matplotlib')

def main():
    import argparse,traceback
    parser=argparse.ArgumentParser(description='PoseFit09G.7 trusted model-bundle release candidate')
    parser.add_argument('--backend',choices=['DSHOW','MSMF'],default='MSMF');parser.add_argument('--camera',type=int,default=0)
    parser.add_argument('--profile',choices=['BALANCED','LOW LATENCY','QUALITY'],default='BALANCED')
    parser.add_argument('--clock-contract',choices=['PACKET_US_V2'],required=True)
    parser.add_argument('--counter-policy',choices=['P0','P1'],default='P0',help='P0 baseline-compatible; P1 observation-only diagnostics')
    parser.add_argument('--trace-file',default='',help='Explicit local trace filename prefix, P1 only; bounded, no images')
    parser.add_argument('--quality-mode',choices=['DIAGNOSTIC_ONLY','OFF'],default='DIAGNOSTIC_ONLY')
    parser.add_argument('--quality-log',default='',help='Explicit bounded local diagnostic log prefix; no images')
    parser.add_argument('--performance-mode',choices=['SAFE','REFERENCE'],default='SAFE')
    parser.add_argument('--perf-diagnostics',action='store_true',help='Bounded local timing summaries only; no recording')
    parser.add_argument('--preflight-only',action='store_true');parser.add_argument('--verify-imports',action='store_true')
    parser.add_argument('--smoke-exit-ms',type=int,default=0,help=argparse.SUPPRESS)
    args=parser.parse_args()
    os.environ['POSEFIT_PERFORMANCE_MODE']=args.performance_mode;os.environ['POSEFIT_PERF_DIAGNOSTICS']='1' if args.perf_diagnostics else '0'
    if args.quality_log and args.quality_mode!='DIAGNOSTIC_ONLY':parser.error('--quality-log requires DIAGNOSTIC_ONLY')
    if args.quality_log and (not args.quality_log.replace('_','').replace('-','').isalnum() or len(args.quality_log)>64):parser.error('Invalid quality log prefix')
    os.environ['POSEFIT_QUALITY_MODE']=args.quality_mode;os.environ['POSEFIT_QUALITY_LOG']=args.quality_log
    if args.trace_file and args.counter_policy!='P1':parser.error('--trace-file requires --counter-policy P1')
    if args.trace_file and (not args.trace_file.replace('_','').replace('-','').isalnum() or len(args.trace_file)>64):parser.error('trace prefix must contain 1-64 letters/digits/underscore/hyphen')
    os.environ['POSEFIT_COUNTER_POLICY']=args.counter_policy;os.environ['POSEFIT_COUNTER_TRACE']=args.trace_file
    if not 0<=args.camera<=63:parser.error('camera index must be 0-63')
    try:
        from app.release_paths import project_root,qt_root
        qt=qt_root()
        if not (qt/'PySide6').is_dir():raise RuntimeError('DEPENDENCY_MISMATCH: approved local Qt bundle unavailable')
        sys.path.insert(0,str(qt))
        import PySide6
        if not Path(PySide6.__file__).resolve().is_relative_to(qt):raise RuntimeError('DEPENDENCY_MISMATCH: unintended Qt module path')
        from app import session,main_window,posefit_adapter,frame_pipeline,bundle_guard
        modules={m.__name__:str(Path(m.__file__).resolve()) for m in [session,main_window,posefit_adapter,frame_pipeline,bundle_guard]}
        if not all(Path(p).is_relative_to(RELEASE/'app') for p in modules.values()):raise RuntimeError('Candidate application import mismatch')
        if args.preflight_only:
            loaded=bundle_guard.preflight();print(json.dumps(dict(PASS=True,performance_mode=args.performance_mode,quality_mode=args.quality_mode,counter_policy=args.counter_policy,persistent_trace=bool(args.trace_file),**loaded.diagnostics),ensure_ascii=False));return 0
        if args.verify_imports:
            print(json.dumps(dict(version='09G.7',performance_mode=args.performance_mode,quality_mode=args.quality_mode,counter_policy=args.counter_policy,persistent_trace=bool(args.trace_file),modules=modules,production_root=str(project_root()),Qt=str(qt),camera_opened=False)));return 0
        from PySide6 import QtWidgets,QtCore
        app=QtWidgets.QApplication(sys.argv);w=main_window.MainWindow(log_dir=RELEASE/'logs'/('desktop_'+uuid.uuid4().hex[:12]))
        w.setWindowTitle(w.windowTitle()+' · '+args.counter_policy+' · '+args.quality_mode+' · '+args.performance_mode)
        w.backend.setCurrentText(args.backend);w.index.setValue(args.camera);w.profile.setCurrentText(args.profile);w.show()
        if args.smoke_exit_ms:QtCore.QTimer.singleShot(args.smoke_exit_ms,w.close)
        return app.exec()
    except Exception as exc:
        log=RELEASE/'logs'/('startup_'+uuid.uuid4().hex[:12]+'.log');log.parent.mkdir(exist_ok=True)
        log.write_text(traceback.format_exc(),encoding='utf-8')
        # Full paths/details only in local log, not ordinary user error text.
        message=str(exc) if getattr(exc,'category',None)=='MODEL_BUNDLE_INVALID' else 'MODEL_BUNDLE_INVALID [DEPENDENCY_MISMATCH]: Không thể khởi tạo ứng dụng. Kiểm tra môi trường đã được phê duyệt. Camera chưa được mở.'
        print(message,file=sys.stderr);return 2

if __name__=='__main__':multiprocessing.freeze_support();raise SystemExit(main())
