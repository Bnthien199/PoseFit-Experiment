"""Shared helpers: locate the H30 release inside desktop/ and import it read-only."""
from pathlib import Path
import functools
import hashlib
import os
import sys

REPO = Path(__file__).resolve().parents[1]
DESKTOP = REPO / 'desktop'
RUNS = DESKTOP / 'runs'
RELEASE = RUNS / 'posefit_09g7_release_v1'
H23 = RUNS / 'posefit_experiment_09h23_final_recognition_rescue_v1'
H24 = RUNS / 'posefit_experiment_09h24_final_hardening_v1'
H30 = RUNS / 'posefit_experiment_09h30_final_application_acceptance_v1'
COLAB = REPO / 'colab'


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def full_environment():
    """True when running inside desktop/.venv with the vendored Qt, i.e. the H30 guard can pass."""
    venv = (DESKTOP / '.venv').resolve()
    return (os.name == 'nt' and Path(sys.prefix).resolve() == venv
            and (RELEASE / 'deps' / 'PySide6').is_dir())


@functools.lru_cache(maxsize=None)
def runtime():
    """Import the H30 runtime module and the H23 specialist exactly as H30 does (no guard)."""
    sys.dont_write_bytecode = True
    # common30 sets the H30 policy environment variables and sys.path; it does not load models.
    sys.path.insert(0, str(H30 / 'code'))
    import common30  # noqa: F401
    import clock_runtime.posefit_runtime as r
    import joblib
    return r, joblib.load(H23 / 'models' / 'upright_runtime.joblib')


@functools.lru_cache(maxsize=None)
def guarded_models():
    """The official H30 loader: release/hash/dependency guard + MLP/scaler/encoder + specialist."""
    sys.path.insert(0, str(H30 / 'code'))
    import common30
    return common30.models()
