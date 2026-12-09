"""Model / StandardScaler / LabelEncoder / specialist loading."""
import io
import json
import unittest

import numpy as np

from _h30 import H23, RELEASE, full_environment, guarded_models, sha256

LABELS = ['plank', 'pushup', 'squat', 'standing']


class ArtifactLoading(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import joblib
        import tensorflow as tf
        manifest = json.loads((RELEASE / 'model_bundle_manifest.json').read_text(encoding='utf-8'))
        cls.blobs = {}
        for role in ('model', 'scaler', 'encoder'):
            item = manifest['artifacts'][role]
            path = RELEASE.parents[1] / item['path']
            assert sha256(path) == item['sha256'], role
            cls.blobs[role] = path
        cls.model = tf.keras.models.load_model(cls.blobs['model'], compile=False, safe_mode=True)
        cls.scaler = joblib.load(io.BytesIO(cls.blobs['scaler'].read_bytes()))
        cls.encoder = joblib.load(io.BytesIO(cls.blobs['encoder'].read_bytes()))

    def test_mlp_shape_and_dtype(self):
        self.assertEqual(tuple(self.model.input_shape), (None, 99))
        self.assertEqual(tuple(self.model.output_shape), (None, 4))
        self.assertEqual(self.model.inputs[0].dtype.name, 'float32')

    def test_scaler_contract(self):
        self.assertEqual(int(self.scaler.n_features_in_), 99)
        self.assertTrue(self.scaler.with_mean and self.scaler.with_std)
        self.assertTrue(np.all(np.asarray(self.scaler.scale_) > 0))

    def test_encoder_label_order(self):
        self.assertEqual(self.encoder.classes_.tolist(), LABELS)
        self.assertEqual(self.encoder.inverse_transform(np.arange(4)).tolist(), LABELS)

    def test_safe_smoke_probabilities(self):
        x = self.scaler.transform(np.zeros((1, 99), dtype=np.float32)).astype(np.float32)
        p = self.model(x, training=False).numpy()[0]
        self.assertEqual(p.shape, (4,))
        self.assertTrue(np.isfinite(p).all())
        self.assertAlmostEqual(float(p.sum()), 1.0, places=4)

    def test_standing_squat_specialist(self):
        import joblib
        spec = json.loads((H23 / 'models/RUNTIME_MANIFEST.json').read_text(encoding='utf-8-sig'))
        self.assertEqual(sha256(H23 / 'models/upright_runtime.joblib'), spec['sha256'])
        bundle = joblib.load(H23 / 'models/upright_runtime.joblib')
        self.assertIsNotNone(bundle)


@unittest.skipUnless(full_environment(), 'requires desktop\\.venv + vendored Qt (run desktop\\install_windows.ps1)')
class OfficialGuardedLoader(unittest.TestCase):
    def test_h30_preflight_passes(self):
        loaded, bundle = guarded_models()
        d = loaded.diagnostics
        self.assertEqual(d['ordered_labels'], LABELS)
        self.assertEqual(d['clock_contract'], 'PACKET_US_V2')
        self.assertFalse(d['camera_opened'])
        self.assertEqual(d['dependencies']['python'], '3.11.9')


if __name__ == '__main__':
    unittest.main()
