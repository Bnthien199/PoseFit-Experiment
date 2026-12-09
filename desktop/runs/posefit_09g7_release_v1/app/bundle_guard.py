"""Fail-closed trusted release binding. No user-selected pickle/model loading."""
import hashlib,io,json,sys,platform,importlib,importlib.metadata as metadata
from dataclasses import dataclass
from pathlib import Path
from . import release_config as config
from .feature_contract import FEATURE_SPEC,ARTIFACT_PATHS
from .release_paths import current_release,contained_path

PUBLIC={
 'MANIFEST_MISSING':'Không tìm thấy cấu hình mô hình đã được phê duyệt.',
 'MANIFEST_UNREADABLE':'Không đọc được cấu hình mô hình đã được phê duyệt.',
 'MANIFEST_MALFORMED':'Cấu hình mô hình không hợp lệ.',
 'SCHEMA_UNSUPPORTED':'Phiên bản cấu hình mô hình chưa được hỗ trợ.',
 'RELEASE_BINDING_MISMATCH':'Cấu hình mô hình không khớp bản phát hành.',
 'ARTIFACT_MISSING':'Không tìm thấy tệp mô hình hoặc tiền xử lý đã được phê duyệt.',
 'HASH_MISMATCH':'Tệp mô hình hoặc tiền xử lý không khớp bản phát hành.',
 'SEMANTIC_LABEL_MISMATCH':'Thứ tự nhãn không khớp với phiên bản mô hình.',
 'FEATURE_MISMATCH':'Đặc trưng đầu vào không khớp phiên bản mô hình.',
 'DEPENDENCY_MISMATCH':'Phiên bản thư viện không tương thích với ứng dụng.',
 'DIMENSION_MISMATCH':'Kích thước mô hình hoặc tiền xử lý không tương thích.',
 'MODEL_LOAD_ERROR':'Không thể khởi tạo mô hình đã được phê duyệt.',
 'RUNTIME_MISMATCH':'Mã xử lý không khớp phiên bản mô hình.',
 'PATH_INVALID':'Đường dẫn bản phát hành không hợp lệ.',
}
class BundleError(RuntimeError):
    category='MODEL_BUNDLE_INVALID'
    def __init__(self,code,detail):
        self.code=code;self.detail=str(detail)
        super().__init__(f'[{code}] {PUBLIC[code]} Camera chưa được mở. Kiểm tra đầy đủ tệp release, dùng .venv đã phê duyệt và chạy preflight hoặc rollback.')

@dataclass
class LoadedBundle:
    classifier:object
    runtime:object
    manifest:dict
    diagnostics:dict

def digest(data):return hashlib.sha256(data).hexdigest()
def read_dependency_versions():
    names=['numpy','tensorflow','mediapipe','opencv-contrib-python','scikit-learn','joblib','PySide6-Essentials','shiboken6']
    return dict(python=platform.python_version(),**{n:metadata.version(n) for n in names})

def validate_release(release=None):
    """All bytes verified before any pickle/model deserialization or runtime import."""
    release=release or current_release()
    try:raw=release.manifest.read_bytes()
    except FileNotFoundError as e:raise BundleError('MANIFEST_MISSING',e) from e
    except OSError as e:raise BundleError('MANIFEST_UNREADABLE',e) from e
    if digest(raw)!=release.manifest_sha256:raise BundleError('RELEASE_BINDING_MISMATCH','Manifest digest differs from trusted release configuration')
    try:m=json.loads(raw)
    except (ValueError,UnicodeError) as e:raise BundleError('MANIFEST_MALFORMED',e) from e
    if not isinstance(m,dict):raise BundleError('MANIFEST_MALFORMED','Manifest root is not an object')
    if type(m.get('schema_version')) is not int or m['schema_version']!=1:raise BundleError('SCHEMA_UNSUPPORTED',m.get('schema_version'))
    if m.get('release_id')!=config.RELEASE_ID or m.get('bundle_id')!=config.BUNDLE_ID:raise BundleError('RELEASE_BINDING_MISMATCH','Release/bundle identity mismatch')
    if m.get('project_root_relative')!=config.PROJECT_ROOT_RELATIVE or m.get('Qt_reference')!=config.QT_REFERENCE:raise BundleError('PATH_INVALID','Release anchor/dependency reference differs')
    if m.get('clock_contract')!=config.CLOCK_MODE or m.get('runtime_module')!=config.RUNTIME_MODULE:raise BundleError('RUNTIME_MISMATCH','Clock contract/module binding differs')
    if m.get('counter_policy_contract')!=config.COUNTER_POLICY_CONTRACT:raise BundleError('RUNTIME_MISMATCH','Counter policy binding differs')
    if m.get('quality_contract')!=config.QUALITY_CONTRACT:raise BundleError('RUNTIME_MISMATCH','Quality contract differs')
    if m.get('performance_contract')!=config.PERFORMANCE_CONTRACT:raise BundleError('RUNTIME_MISMATCH','Performance contract differs')
    if m.get('release_contract')!=config.RELEASE_CONTRACT:raise BundleError('RUNTIME_MISMATCH','Release hardening contract differs')
    if m.get('feature_spec')!=FEATURE_SPEC:raise BundleError('FEATURE_MISMATCH','Raw XYZ99 source-backed feature contract differs')
    expected=list(config.APPROVED_LABELS)
    if m.get('ordered_labels')!=expected or m.get('index_to_activity')!={str(i):s for i,s in enumerate(expected)}:raise BundleError('SEMANTIC_LABEL_MISMATCH','Manifest ordered mapping differs from trusted release')
    if m.get('input_shape')!=[None,99] or m.get('output_shape')!=[None,len(expected)] or m.get('model_dtype')!='float32':raise BundleError('DIMENSION_MISMATCH','Manifest tensor contract differs')
    if m.get('scaler_contract')!=dict(n_features=99,with_mean=True,with_std=True):raise BundleError('FEATURE_MISMATCH','Scaler contract differs')
    if not isinstance(m.get('artifacts'),dict) or set(m['artifacts'])!=set(ARTIFACT_PATHS):raise BundleError('MANIFEST_MALFORMED','Artifact roles differ')
    paths={};blobs={}
    for role,rel in ARTIFACT_PATHS.items():
        item=m['artifacts'][role]
        if not isinstance(item,dict) or item.get('path')!=rel:raise BundleError('PATH_INVALID',f'{role}: not the approved relative artifact path')
        try:p=contained_path(release.root,item['path'])
        except (TypeError,ValueError) as e:raise BundleError('PATH_INVALID',e) from e
        try:data=p.read_bytes()
        except OSError as e:raise BundleError('ARTIFACT_MISSING',f'{role}: {e}') from e
        if digest(data)!=item.get('sha256'):raise BundleError('HASH_MISMATCH',f'{role}: {p}')
        paths[role]=p;blobs[role]=data
    if m['artifacts']['runtime']['sha256']!=config.RUNTIME_SHA256:raise BundleError('RUNTIME_MISMATCH','Runtime pin differs')
    try:actual=read_dependency_versions()
    except Exception as e:raise BundleError('DEPENDENCY_MISMATCH',e) from e
    if actual!=m.get('dependencies'):raise BundleError('DEPENDENCY_MISMATCH',dict(expected=m.get('dependencies'),actual=actual))
    try:
        from .environment_guard import validate_environment
        validate_environment(json.loads(blobs['qt_manifest']))
    except Exception as e:raise BundleError('DEPENDENCY_MISMATCH',e) from e
    return release,m,paths,blobs,actual

def _runtime(root):
    release=current_release().release
    if str(release) in sys.path:sys.path.remove(str(release))
    sys.path.insert(0,str(release));r=importlib.import_module(config.RUNTIME_MODULE)
    expected=root/config.RUNTIME_RELATIVE
    if Path(r.__file__).resolve()!=expected or r.ROOT!=root or r.mp.__version__!='0.10.21' or r.CLOCK_CONTRACT!=config.CLOCK_MODE:raise BundleError('RUNTIME_MISMATCH','Candidate runtime path/version/clock mismatch')
    aliases=[name for name,mod in tuple(sys.modules.items()) if name!=config.RUNTIME_MODULE and getattr(mod,'__file__',None) and Path(mod.__file__).resolve()==expected]
    if aliases:raise BundleError('RUNTIME_MISMATCH',f'Duplicate candidate runtime identities: {aliases}')
    return r

def _load_objects(paths,blobs):
    import joblib,tensorflow as tf
    # Pickles consume the exact verified byte snapshots, never re-open mutable paths.
    scaler=joblib.load(io.BytesIO(blobs['scaler']));encoder=joblib.load(io.BytesIO(blobs['encoder']))
    # Keras2.15 takes a path for .keras. Recheck before and after safe-mode load.
    if digest(paths['model'].read_bytes())!=digest(blobs['model']):raise BundleError('HASH_MISMATCH','Model changed before Keras load')
    model=tf.keras.models.load_model(paths['model'],compile=False,safe_mode=True)
    if digest(paths['model'].read_bytes())!=digest(blobs['model']):raise BundleError('HASH_MISMATCH','Model changed during Keras load')
    return model,scaler,encoder

def validate_objects(model,scaler,encoder,m):
    import numpy as np
    try:
        labels=encoder.classes_.tolist()
        inverse=encoder.inverse_transform(np.arange(len(labels))).tolist()
    except Exception as e:raise BundleError('SEMANTIC_LABEL_MISMATCH',e) from e
    if labels!=m['ordered_labels'] or labels!=list(config.APPROVED_LABELS) or len(set(labels))!=len(labels) or inverse!=labels:raise BundleError('SEMANTIC_LABEL_MISMATCH',dict(actual=labels,inverse=inverse))
    try:
        shape_ok=(tuple(model.input_shape)==(None,99) and tuple(model.output_shape)==(None,len(labels)) and int(scaler.n_features_in_)==99 and model.inputs[0].dtype.name=='float32' and model.outputs[0].dtype.name=='float32')
    except Exception as e:raise BundleError('DIMENSION_MISMATCH',e) from e
    if not shape_ok:raise BundleError('DIMENSION_MISMATCH','Loaded model/scaler shape or dtype mismatch')
    try:
        arrays=[np.asarray(scaler.mean_),np.asarray(scaler.scale_),np.asarray(scaler.var_)]
        valid=scaler.with_mean is True and scaler.with_std is True and all(x.shape==(99,) and np.isfinite(x).all() for x in arrays) and np.all(arrays[1]>0) and np.all(arrays[2]>=0)
    except Exception as e:raise BundleError('FEATURE_MISMATCH',e) from e
    if not valid:raise BundleError('FEATURE_MISMATCH','Stored StandardScaler parameters invalid')
    return labels

def preflight(release=None):
    release,m,paths,blobs,deps=validate_release(release)
    try:
        r=_runtime(release.root);model,scaler,encoder=_load_objects(paths,blobs);labels=validate_objects(model,scaler,encoder,m)
        # Keep original Classifier.update/reset and exact initialization operations;
        # avoid original constructor's unverified pickle path re-open.
        c=r.Classifier.__new__(r.Classifier);c.model=model;c.scaler=scaler;c.classes=encoder.classes_.copy();c.threshold=.65;c.smoothing_seconds=.20
        c.infer=r.tf.function(lambda x:c.model(x,training=False),autograph=False,input_signature=[r.tf.TensorSpec([None,99],r.tf.float32)])
        c.infer(r.tf.zeros((1,99)));c.reset()
        features=scaler.transform(r.np.zeros((1,99),dtype=r.np.float32)).astype(r.np.float32)
        p=c.infer(features).numpy()[0]
        if p.shape!=(4,) or not r.np.isfinite(p).all() or r.np.any(p<0) or r.np.any(p>1) or not r.np.isclose(p.sum(),1,atol=1e-4):raise ValueError('Safe smoke returned invalid probabilities')
        diagnostics=dict(release_id=config.RELEASE_ID,release_root=str(release.release),project_root=str(release.root),Qt_reference=config.QT_REFERENCE,clock_contract=config.CLOCK_MODE,runtime_module=config.RUNTIME_MODULE,runtime_path=str(paths['runtime']),runtime_sha256=config.RUNTIME_SHA256,bundle_id=m['bundle_id'],manifest_sha256=release.manifest_sha256,ordered_labels=labels,index_to_activity=m['index_to_activity'],dependencies=deps,smoke_probability=p.tolist(),camera_opened=False)
        return LoadedBundle(c,r,m,diagnostics)
    except BundleError:raise
    except Exception as e:raise BundleError('MODEL_LOAD_ERROR',e) from e
