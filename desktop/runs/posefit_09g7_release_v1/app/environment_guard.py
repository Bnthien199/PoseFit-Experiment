"""Exact local dependency and module identity checks; no fallback or repair."""
import hashlib,importlib.util,os,struct,sys
from pathlib import Path
from .release_paths import release_root
def validate_environment(vendor_manifest):
    if os.name!='nt' or struct.calcsize('P')!=8:raise ValueError('Approved environment requires64bitWindows')
    for name in ['numpy','tensorflow','mediapipe','cv2','sklearn','joblib','PySide6','shiboken6']:
        if importlib.util.find_spec(name) is None:raise ValueError('Required module unavailable: '+name)
    root=release_root().resolve();qt=(root/'deps').resolve()
    approved_site=(root.parent.parent/'.venv/Lib/site-packages').resolve()
    for name in ['numpy','tensorflow','mediapipe','cv2','sklearn','joblib']:
        origin=importlib.util.find_spec(name).origin
        if not origin or not Path(origin).resolve().is_relative_to(approved_site):raise ValueError('Foreign environment module: '+name)
    if vendor_manifest.get('schema_version')!=1 or not vendor_manifest.get('files'):raise ValueError('Invalid dependency inventory')
    for relative,item in vendor_manifest['files'].items():
        p=(root/relative).resolve()
        if not p.is_relative_to(qt) or '..' in Path(relative).parts:raise ValueError('Dependency path outside packaged deps')
        if not p.is_file() or p.stat().st_size!=item['bytes']:raise ValueError('Missing/size mismatch dependency: '+relative)
        h=hashlib.sha256()
        with p.open('rb') as f:
            for chunk in iter(lambda:f.read(4*1024*1024),b''):h.update(chunk)
        if h.hexdigest()!=item['sha256']:raise ValueError('Dependency hash mismatch: '+relative)
    for name in ['PySide6','shiboken6']:
        spec=importlib.util.find_spec(name)
        if not spec.origin or not Path(spec.origin).resolve().is_relative_to(qt):raise ValueError('Foreign Qt module identity: '+name)
    seen={}
    for name,module in tuple(sys.modules.items()):
        path=getattr(module,'__file__',None)
        if not path:continue
        p=Path(path).resolve()
        if (name=='app' or name.startswith('app.')) and not p.is_relative_to(root/'app'):
            raise ValueError('Application module loaded from another release: '+name)
        if p.is_relative_to(root/'app'):
            if p in seen and seen[p]!=name:raise ValueError('Duplicate application module identity: '+name)
            seen[p]=name
            if not name.startswith('app'):raise ValueError('Foreign application module alias: '+name)
    return dict(platform='Windows64',Qt_root=str(qt),vendor_files=len(vendor_manifest['files']),no_old_application_or_Qt_fallback=True)
