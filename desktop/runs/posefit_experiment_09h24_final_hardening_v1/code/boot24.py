"""H24 isolated research candidate. Never write to prior runs."""
from pathlib import Path
import os,sys,json,csv,hashlib
OUT=Path(__file__).resolve().parents[1]
ROOT=OUT.parents[1]
H23=ROOT/'runs/posefit_experiment_09h23_final_recognition_rescue_v1'
H22=ROOT/'runs/posefit_experiment_09h22_offline_recovery_v1'
H21=ROOT/'runs/posefit_experiment_09h21_webcam_acceptance_v1'
H20=ROOT/'runs/posefit_experiment_09h20_runtime_recovery_v1'
H10=ROOT/'runs/posefit_experiment_09h10_final_demo_validation_v1'
H8=ROOT/'runs/posefit_experiment_09h8_improvement_pilot_v1'
RELEASE=ROOT/'runs/posefit_09g7_release_v1'
sys.dont_write_bytecode=True
os.environ.update(PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='1',TF_CPP_MIN_LOG_LEVEL='2',MPLCONFIGDIR=str(OUT/'cache/matplotlib'))
for s in (sys.stdout,sys.stderr):
    if hasattr(s,'reconfigure'):s.reconfigure(encoding='utf-8')
for d in ('audit','logs','cache','sessions'): (OUT/d).mkdir(exist_ok=True)
sys.path[:0]=[str(OUT/'code'),str(RELEASE/'deps'),str(RELEASE),str(H8/'code'),str(H23/'code')]
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def rows(p):
    with Path(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def target(p):
    p=Path(p).resolve()
    if not p.is_relative_to(OUT):raise ValueError('Output outside H24')
    p.parent.mkdir(parents=True,exist_ok=True);return p
def save(p,v):target(p).write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
def table(p,data,fields=None):
    data=list(data);fields=fields or list(data[0])
    with target(p).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fields);w.writeheader();w.writerows(data)
def runtime():
    from app.bundle_guard import preflight
    return preflight()
def load_bundle():
    import joblib
    if (OUT/'RUNTIME_MANIFEST.json').exists():
        for rel,pin in read(OUT/'RUNTIME_MANIFEST.json')['pinned_files'].items():
            p=ROOT/rel
            if not p.is_relative_to(ROOT) or sha(p)!=pin['sha256']:raise ValueError('Pinned runtime dependency changed: '+rel)
    m=read(H23/'models/RUNTIME_MANIFEST.json')
    if sha(H23/'models/upright_runtime.joblib')!=m['sha256'] or sha(H23/'code/features23.py')!=m['feature_implementation_sha256']:raise ValueError('H23 contract changed')
    return joblib.load(H23/'models/upright_runtime.joblib')
