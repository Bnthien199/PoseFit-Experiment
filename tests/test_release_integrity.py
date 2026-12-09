"""Release integrity: byte-exact H30 files, manifests and Colab assets (standard library only)."""
import ast
import json
import unittest
import zipfile

from _h30 import COLAB, DESKTOP, H23, H24, H30, RELEASE, RUNS, sha256

COLAB_ZIP_SHA256 = '534b38c9bd971e3cea8236973692a1f3ae8297f0ea1bf219626c19b34c9c7860'
NOTEBOOK_SHA256 = 'c8136256da4fc977525f842dffc601c418718545f34d130f47470f6fa47b051e'


class ReleaseIntegrity(unittest.TestCase):
    def test_h30_sources_and_models_are_byte_exact(self):
        lines = (DESKTOP / 'RELEASE_SHA256SUMS.txt').read_text(encoding='utf-8').split('\n')
        entries = [line.split('  ', 1) for line in lines if line.strip()]
        self.assertEqual(len(entries), 52)
        for digest, rel in entries:
            with self.subTest(rel=rel):
                self.assertEqual(sha256(DESKTOP / rel), digest)

    def test_model_bundle_manifest_binding(self):
        import sys
        sys.path.insert(0, str(RELEASE))
        from app import release_config
        raw = (RELEASE / 'model_bundle_manifest.json').read_bytes()
        self.assertEqual(sha256(RELEASE / 'model_bundle_manifest.json'), release_config.MANIFEST_SHA256)
        manifest = json.loads(raw)
        self.assertEqual(manifest['ordered_labels'], ['plank', 'pushup', 'squat', 'standing'])
        for role, item in manifest['artifacts'].items():
            with self.subTest(role=role):
                self.assertEqual(sha256(DESKTOP / item['path']), item['sha256'])

    def test_h24_and_h23_pins(self):
        pins = json.loads((H24 / 'RUNTIME_MANIFEST.json').read_text(encoding='utf-8-sig'))['pinned_files']
        for rel, pin in pins.items():
            with self.subTest(rel=rel):
                self.assertEqual(sha256(DESKTOP / rel), pin['sha256'])
        spec = json.loads((H23 / 'models/RUNTIME_MANIFEST.json').read_text(encoding='utf-8-sig'))
        self.assertEqual(sha256(H23 / 'models/upright_runtime.joblib'), spec['sha256'])
        self.assertEqual(sha256(H30 / 'code/features23.py'), spec['feature_implementation_sha256'])

    def test_pip_generated_overlay_matches_vendor_manifest(self):
        files = json.loads((RELEASE / 'dependency_manifest.json').read_text(encoding='utf-8'))['files']
        overlay = DESKTOP / 'vendor' / 'pip_generated'
        found = [p for p in overlay.rglob('*') if p.is_file()]
        self.assertEqual(len(found), 27)
        for p in found:
            rel = p.relative_to(overlay).as_posix()
            with self.subTest(rel=rel):
                self.assertEqual(sha256(p), files[rel]['sha256'])

    def test_colab_assets_match_desktop_release(self):
        self.assertEqual(sha256(COLAB / 'PoseFit_colab_assets.zip'), COLAB_ZIP_SHA256)
        with zipfile.ZipFile(COLAB / 'PoseFit_colab_assets.zip') as z:
            self.assertIsNone(z.testzip())
            manifest = json.loads(z.read('posefit_colab/SOURCE_MANIFEST.json'))
            prefix = 'source/dataset/'
            shared = 0
            for item in manifest['files']:
                import hashlib
                data = z.read('posefit_colab/' + item['path'])
                self.assertEqual(hashlib.sha256(data).hexdigest(), item['sha256'], item['path'])
                if item['path'].startswith(prefix):
                    desktop_copy = DESKTOP / item['path'][len(prefix):]
                    self.assertTrue(desktop_copy.is_file(), item['path'])
                    self.assertEqual(sha256(desktop_copy), item['sha256'], item['path'])
                    shared += 1
            self.assertEqual(shared, 36)

    def test_notebook_structure(self):
        path = COLAB / 'PoseFit.ipynb'
        self.assertEqual(sha256(path), NOTEBOOK_SHA256)
        nb = json.loads(path.read_text(encoding='utf-8'))
        self.assertEqual(nb['nbformat'], 4)
        code = [c for c in nb['cells'] if c['cell_type'] == 'code']
        self.assertEqual(len(nb['cells']), 23)
        for i, cell in enumerate(code):
            self.assertFalse(cell.get('outputs'), f'code cell {i} has stored outputs')
            source = ''.join(cell['source'])
            ast.parse('\n'.join(l for l in source.splitlines() if not l.lstrip().startswith(('!', '%'))))
        text = path.read_text(encoding='utf-8')
        self.assertIn('PoseFit_colab_assets.zip', text)

    def test_no_research_candidates_shipped(self):
        names = {p.name.lower() for p in RUNS.rglob('*')}
        for forbidden in ('c5', 'c4h', 'c_combined', 'f1', 's1'):
            self.assertFalse(any(n.startswith(forbidden + '_') or n == forbidden for n in names), forbidden)
        self.assertEqual(sorted(p.name for p in RUNS.iterdir()), [
            'posefit_09g7_release_v1',
            'posefit_experiment_09h23_final_recognition_rescue_v1',
            'posefit_experiment_09h24_final_hardening_v1',
            'posefit_experiment_09h30_final_application_acceptance_v1'])


if __name__ == '__main__':
    unittest.main()
