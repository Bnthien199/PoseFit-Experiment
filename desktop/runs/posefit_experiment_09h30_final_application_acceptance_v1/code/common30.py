import csv,datetime,hashlib,json,os,sys,copy,time
from pathlib import Path
BASE=Path(__file__).resolve().parents[1];ROOT=BASE.parents[1];PROJECT=ROOT.parent
def runpath(n):return ROOT/'runs'/n
H10=runpath('posefit_experiment_09h10_final_demo_validation_v1');H23=runpath('posefit_experiment_09h23_final_recognition_rescue_v1');H24=runpath('posefit_experiment_09h24_final_hardening_v1');H27=runpath('posefit_experiment_09h27_targeted_recognition_recovery_v1');H28=runpath('posefit_experiment_09h28_deep_pipeline_recovery_v1');H29=runpath('posefit_experiment_09h29_guided_exercise_validation_v1');H8=runpath('posefit_experiment_09h8_improvement_pilot_v1');RELEASE=runpath('posefit_09g7_release_v1')
sys.dont_write_bytecode=True
def environment():
 os.environ.update(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',TF_CPP_MIN_LOG_LEVEL='2',MPLCONFIGDIR=str(BASE/'cache/matplotlib'),POSEFIT_PERFORMANCE_MODE='SAFE',POSEFIT_PERF_DIAGNOSTICS='0',POSEFIT_COUNTER_POLICY='P0',POSEFIT_COUNTER_TRACE='',POSEFIT_QUALITY_MODE='DIAGNOSTIC_ONLY',POSEFIT_QUALITY_LOG='')
environment();sys.path[:0]=[str(BASE/'code'),str(RELEASE/'deps'),str(RELEASE),str(ROOT)]
def native(p):
 p=Path(os.path.abspath(p));return Path('\\\\?\\'+str(p)) if os.name=='nt' and not str(p).startswith('\\\\?\\') else p
def files(folder):
 for p in native(folder).rglob('*'):
  if p.is_file():yield Path(str(p)[4:]) if str(p).startswith('\\\\?\\') else p
def sha(p):
 h=hashlib.sha256()
 with native(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024**2),b''):h.update(b)
 return h.hexdigest()
def load(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def rows(p):
 with Path(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def own(p):
 p=Path(p);assert p.resolve().is_relative_to(BASE);p.parent.mkdir(parents=True,exist_ok=True);return p
def dump(p,v):own(p).write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
def text(p,s):own(p).write_text(s.strip()+'\n',encoding='utf8')
def table(p,data,fields=None):
 data=list(data)
 with own(p).open('w',newline='',encoding='utf-8-sig') as f:w=csv.DictWriter(f,fields or list(data[0]));w.writeheader();w.writerows(data)
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def models():
 from app.bundle_guard import preflight
 import joblib
 for rel,pin in load(H24/'RUNTIME_MANIFEST.json')['pinned_files'].items():assert sha(ROOT/rel)==pin['sha256'],rel
 loaded=preflight();pin=load(H23/'models/RUNTIME_MANIFEST.json');assert sha(H23/'models/upright_runtime.joblib')==pin['sha256'];assert sha(BASE/'code/features23.py')==pin['feature_implementation_sha256'];return loaded,joblib.load(H23/'models/upright_runtime.joblib')
def memory_bytes():
 import ctypes
 from ctypes import wintypes
 class Memory(ctypes.Structure):
  _fields_=[('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD)]+[(n,ctypes.c_size_t) for n in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]
 info=Memory();info.cb=ctypes.sizeof(info);proc=ctypes.windll.kernel32.GetCurrentProcess;proc.restype=wintypes.HANDLE;query=ctypes.windll.psapi.GetProcessMemoryInfo;query.argtypes=[wintypes.HANDLE,ctypes.POINTER(Memory),wintypes.DWORD];query.restype=wintypes.BOOL
 return int(info.WorkingSetSize) if query(proc(),ctypes.byref(info),info.cb) else None
