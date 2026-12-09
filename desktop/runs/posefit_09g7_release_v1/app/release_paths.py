"""Explicit source-relative release paths, never search CWD or nearby models."""
from pathlib import Path
from dataclasses import dataclass
from . import release_config as config

@dataclass(frozen=True)
class TrustedRelease:
    release:Path
    root:Path
    manifest:Path
    manifest_sha256:str

def release_root():return Path(__file__).resolve().parent.parent
def project_root():return (release_root()/config.PROJECT_ROOT_RELATIVE).resolve()
def qt_root():return project_root()/config.QT_REFERENCE
def current_release():
    release=release_root()
    return TrustedRelease(release,project_root(),release/'model_bundle_manifest.json',config.MANIFEST_SHA256)

def contained_path(root,relative):
    relative_path=Path(relative)
    if relative_path.is_absolute() or '..' in relative_path.parts:raise ValueError('Artifact must be an explicit project-relative path')
    resolved=(root/relative_path).resolve()
    if not resolved.is_relative_to(root.resolve()):raise ValueError('Artifact resolves outside verified project root')
    return resolved
