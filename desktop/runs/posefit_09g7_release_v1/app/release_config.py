"""Explicit trusted release configuration; never regenerated at startup."""
RELEASE_ID='posefit-09g7-release-v1'
BUNDLE_ID='posefit-approved-mlp-rawxyz99-v1'
MANIFEST_SHA256='a57218ae25547e86ad0e1673eb482ca97bd4e64d49b2f5e19b4c55634b86899e'
APPROVED_LABELS=('plank', 'pushup', 'squat', 'standing')
PROJECT_ROOT_RELATIVE='../..'
QT_REFERENCE='runs/posefit_09g7_release_v1/deps'
RUNTIME_SHA256='3334f25cc2541ff18aad1dfec6188c2d4779c74c7162630f58bb4c34e7d18e0d'
RUNTIME_RELATIVE='runs/posefit_09g7_release_v1/clock_runtime/posefit_runtime.py'
RUNTIME_MODULE='clock_runtime.posefit_runtime'
CLOCK_MODE='PACKET_US_V2'
COUNTER_POLICY_CONTRACT={'default': 'P0', 'supported': ['P0', 'P1'], 'P1': 'observation only; exact P0 decisions', 'P2': 'NOT IMPLEMENTED; no justified bilateral/phase identity contract', 'hot_swap': False}
QUALITY_CONTRACT={'version': 'LANDMARK_QUALITY_V1', 'default': 'DIAGNOSTIC_ONLY', 'supported': ['OFF', 'DIAGNOSTIC_ONLY'], 'behavior_changing_modes': [], 'model_inputs_changed': False}
PERFORMANCE_CONTRACT={'version': 'PERFORMANCE_SAFE_V1', 'default': 'SAFE', 'supported': ['SAFE', 'REFERENCE'], 'default_width_cap': 640, 'default_model_complexity': 1, 'behavior_changing_modes': 'Offline only; no app override', 'OpenCV_thread_policy': 'unchanged;one-threadprototype rejected aftermeasuredresize regression'}
RELEASE_CONTRACT={'version': 'RELEASE_HARDENING_V1', 'base': '09G6_COMPLETE', 'single_entrypoint': 'launch.py', 'legacy_direct_main': 'DISABLED', 'event_history_capacity': 2048, 'disk_audit': 'FULL existing lifecycle JSONL', 'discovery': 'owned nonblocking reap; no close while alive', 'dependencies': 'release-local Qt+approved model bundle; existing exact .venv', 'discovery_preflight': 'Release/assets/versions/vendor hashes validated before every native probe', 'discovery_timeout_seconds': 15, 'discovery_validation_deadline_seconds': 60, 'discovery_phase': 'Shared integer ready flag separates approvedrelease validation from camera open/read; profiling clock only', 'discovery_cancel': 'Stop Camera or Esc, including delayed owned cleanup'}
