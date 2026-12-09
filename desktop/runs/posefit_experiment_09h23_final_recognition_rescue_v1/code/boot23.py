"""09H.23 isolated outputs; unique module name avoids legacy review bootstrap collisions."""
from pathlib import Path
import os, sys, json, csv, hashlib
for stream in (sys.stdout,sys.stderr):
    if hasattr(stream,'reconfigure'):stream.reconfigure(encoding='utf-8')

OUT = Path(__file__).resolve().parents[1]
ROOT = OUT.parents[1]
RELEASE = ROOT/'runs/posefit_09g7_release_v1'
H5 = ROOT/'runs/posefit_experiment_09h5_review_closure_v1'
H6 = ROOT/'runs/posefit_experiment_09h6_real_video_evaluation_v1'
H7 = ROOT/'runs/posefit_experiment_09h7_root_cause_v1'
H8 = ROOT/'runs/posefit_experiment_09h8_improvement_pilot_v1'
H9 = ROOT/'runs/posefit_experiment_09h9_demo_reliability_v1'
H10 = ROOT/'runs/posefit_experiment_09h10_final_demo_validation_v1'
H11 = ROOT/'runs/posefit_experiment_09h11_targeted_upgrade_v1'
H12 = ROOT/'runs/posefit_experiment_09h12_final_ai_upgrade_v1'
H13 = ROOT/'runs/posefit_experiment_09h13_final_improvement_v1'
H14 = ROOT/'runs/posefit_experiment_09h14_last_improvement_v1'
H15 = ROOT/'runs/posefit_experiment_09h15_advanced_improvement_v1'
H16 = ROOT/'runs/posefit_experiment_09h16_model_improvement_v1'
H17 = ROOT/'runs/posefit_experiment_09h17_targeted_model_v1'
AUDIT17 = ROOT/'runs/posefit_audit_09h17_20261116T101800Z_e5ae1234_v1'
H18 = ROOT/'runs/posefit_experiment_09h18_data_remediation_v1'
H18B = ROOT/'runs/posefit_experiment_09h18b_final_training_v1'
H18C = ROOT/'runs/posefit_experiment_09h18c_pushup_recovery_v1'
H20 = ROOT/'runs/posefit_experiment_09h20_runtime_recovery_v1'
H22 = ROOT/'runs/posefit_experiment_09h22_offline_recovery_v1'
H21 = ROOT/'runs/posefit_experiment_09h21_webcam_acceptance_v1'
H19 = ROOT/'runs/posefit_experiment_09h19_performance_recovery_v1'
CNN06 = ROOT/'runs/temporal_cnn_06b_v1'
TEMP06 = ROOT/'runs/temporal_preparation_06a_v1'
FROZEN = H17/'sessions/20261116T101800Z_e5ae1234'
RECOVERY = ROOT/'runs/posefit_experiment_09h12_standing_plank_recovery_v1'
sys.dont_write_bytecode = True
os.environ.update(PYTHONDONTWRITEBYTECODE='1', TF_CPP_MIN_LOG_LEVEL='2',
    MPLCONFIGDIR=str(OUT/'cache/matplotlib'), POSEFIT_PERFORMANCE_MODE='SAFE',
    POSEFIT_PERF_DIAGNOSTICS='0', POSEFIT_COUNTER_POLICY='P0',
    POSEFIT_COUNTER_TRACE='', POSEFIT_QUALITY_MODE='DIAGNOSTIC_ONLY', POSEFIT_QUALITY_LOG='')
sys.path[:0] = [str(OUT/'code'), str(RELEASE/'deps'), str(RELEASE), str(H8/'code')]
(OUT/'logs').mkdir(exist_ok=True)

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    return h.hexdigest()

def read(path): return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def rows(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))

def output_path(path):
    path=Path(path).resolve()
    if not path.is_relative_to(OUT): raise ValueError('Output must stay in the 09H.23 candidate')
    path.parent.mkdir(parents=True,exist_ok=True)
    return path

def save(path,value):
    with output_path(path).open('x',encoding='utf-8') as f:
        json.dump(value,f,ensure_ascii=False,indent=2,allow_nan=False)

def table(path,data):
    data=list(data)
    if not data: raise ValueError('Empty evidence table')
    with output_path(path).open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,list(data[0]));w.writeheader();w.writerows(data)

def common_module():
    import common
    os.environ['MPLCONFIGDIR']=str(OUT/'cache/matplotlib')
    return common

def prepare():
    common=common_module();verify=common.ev.verify_manifest
    exceptions=read(H9/'audit/source_integrity_exception.json')['exceptions']
    def scoped(root,items):
        errors=verify(root,items)
        for e in exceptions:
            p=ROOT/e['path']
            if p.parent==root and p.name in errors and sha(p)==e['actual_sha256'] and items[p.name]['sha256']==e['expected_sha256']:
                errors.remove(p.name)
        return errors
    common.ev.verify_manifest=scoped
    try:return common.ev.prepare()
    finally:common.ev.verify_manifest=verify

def snapshot():
    paths={ROOT/p for p in read(H11/'audit/preservation_before.json')}
    for d in (RELEASE,H5,H6,H7,H8,H9,H10,H11,H12,H13,H14,H15,H16,H17,H18,H18B,H18C,H19,CNN06,TEMP06,AUDIT17,RECOVERY,ROOT/'training_data',ROOT/'models',ROOT/'thucnghiem'):
        # Legacy software fixture folders have deliberately >260-character paths;
        # they are not source/GT/model inputs. Do not traverse or mutate them.
        for parent,dirs,files in os.walk(d):
            dirs[:]=[x for x in dirs if x not in ('verification','__pycache__')]
            paths.update(Path(parent)/name for name in files)
    paths.update(ROOT/x['filepath'] for x in rows(ROOT/'metadata.csv'))
    paths.update(ROOT/p for p in ('metadata.csv','pose_features.csv','04_create_metadata.py','05_extract_landmarks.py','08_prepare_training.py','posefit_training.py'))
    return {p.relative_to(ROOT).as_posix():dict(bytes=p.stat().st_size,mtime_ns=p.stat().st_mtime_ns,sha256=sha(p)) for p in sorted(paths)}

def pilot_imports(): return common_module()

def recording_context(rid):
    selected={x['recording_id']:x for x in rows(H8/'COHORT_INVENTORY.csv') if x['selected']=='True'}
    if rid not in selected:raise ValueError('Only selected development recordings are supported by the replay registry')
    catalog=common_module().ev.review.Catalog();ctx=catalog.context(rid);record=selected[rid]
    if ctx['record']['video_sha256']!=record['video_sha256']:raise ValueError('Recording source binding mismatch')
    return catalog,ctx,record
