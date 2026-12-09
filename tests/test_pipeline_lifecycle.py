"""End-to-end H30 Engine and Qt GUI session lifecycle on synthetic frames.

Requires the full desktop environment (desktop\\.venv + vendored Qt). The GUI runs with
the Qt "offscreen" platform. The only test double is the frame source: a synthetic
black-frame source replaces the pinned historical recordings (which are not published).
The H30 Engine, Worker and Window code run unchanged.
"""
import os
import time
import unittest

import numpy as np

from _h30 import full_environment, guarded_models


class SyntheticSource:
    """Same contract as source30.RecordingSource: next() -> (bgr, ns, key, index) or None."""

    def __init__(self, rid, frames=400, step_ns=33_333_333):
        self.key = 'SYNTHETIC:' + str(rid); self.i = 0; self.n = frames; self.step = step_ns; self.closed = False

        class Cap:
            def __init__(self): self.open = True
            def isOpened(self): return self.open
            def release(self): self.open = False
        self.cap = Cap()

    def next(self):
        if self.closed:
            raise RuntimeError('Source closed')
        if self.i >= self.n:
            return None
        i = self.i; self.i += 1
        return np.zeros((480, 640, 3), np.uint8), i * self.step, self.key, i

    def close(self):
        self.cap.release(); self.closed = True


@unittest.skipUnless(full_environment(), 'requires desktop\\.venv + vendored Qt (run desktop\\install_windows.ps1)')
class EnginePipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.loaded, cls.bundle = guarded_models()
        from engine30 import Engine
        cls.Engine = Engine

    def test_missing_observation_no_pose_no_credit(self):
        e = self.Engine(self.loaded, self.bundle)
        try:
            src = SyntheticSource('np', frames=45)
            out = []
            while (item := src.next()) is not None:
                img, ns, key, idx = item
                out.append(e.process(img, ns, key, idx, (1, 0)))
            self.assertEqual({p.output['label'] for p in out}, {'No Pose'})
            last = out[-1].output
            self.assertFalse(last['pose_present'])
            self.assertEqual((last['squat'], last['pushup']), (0, 0))
            self.assertEqual((last['plank_total'], last['plank_best']), (0, 0))
            self.assertEqual(out[-1].landmarks, ())
        finally:
            e.close()

    def test_engine_rejects_duplicate_timestamp(self):
        e = self.Engine(self.loaded, self.bundle)
        try:
            img = np.zeros((480, 640, 3), np.uint8)
            e.process(img, 0, 'SYNTHETIC:x', 0, (1, 0))
            with self.assertRaises(ValueError):
                e.process(img, 0, 'SYNTHETIC:x', 1, (1, 0))
        finally:
            e.close()

    def test_engine_rejects_source_switch_without_reset(self):
        e = self.Engine(self.loaded, self.bundle)
        try:
            img = np.zeros((480, 640, 3), np.uint8)
            e.process(img, 0, 'SYNTHETIC:a', 0, (1, 0))
            with self.assertRaises(ValueError):
                e.process(img, 33_000_000, 'SYNTHETIC:b', 1, (1, 0))
            e.reset()
            p = e.process(img, 66_000_000, 'SYNTHETIC:b', 0, (1, 1))
            self.assertEqual(p.output['label'], 'No Pose')
        finally:
            e.close()


@unittest.skipUnless(full_environment(), 'requires desktop\\.venv + vendored Qt (run desktop\\install_windows.ps1)')
class GuiSessionLifecycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        cls.loaded, cls.bundle = guarded_models()
        from PySide6 import QtWidgets
        import worker30
        cls.worker30 = worker30
        cls.original_source = worker30.RecordingSource
        worker30.RecordingSource = SyntheticSource
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        from gui30 import Window
        cls.Window = Window

    @classmethod
    def tearDownClass(cls):
        cls.worker30.RecordingSource = cls.original_source

    def until(self, cond, timeout=60):
        end = time.time() + timeout
        while time.time() < end:
            self.app.processEvents()
            if cond():
                return True
            time.sleep(.005)
        return False

    def test_start_reset_stop(self):
        w = self.Window(self.loaded, self.bundle)
        seen = []
        w.accepted.connect(seen.append)
        try:
            self.assertTrue(w.start.isEnabled()); self.assertFalse(w.stop.isEnabled())
            rid = w.sources.itemData(1)
            self.assertTrue(w.begin(spec=dict(recording=rid), pace=False))
            self.assertFalse(w.start.isEnabled()); self.assertTrue(w.stop.isEnabled()); self.assertTrue(w.reset.isEnabled())
            self.assertTrue(self.until(lambda: len(seen) >= 10), 'no packets rendered after Start')
            self.assertTrue(all(p.token[1] == 0 for p in seen))
            # Reset: new revision, old packets rejected, totals restart from zero.
            w.request_reset()
            self.assertEqual(w.active_token[1], 1)
            self.assertEqual(w.stats.text(), 'Squat: 0 | Push-up: 0')
            n = len(seen)
            self.assertTrue(self.until(lambda: any(p.token[1] == 1 for p in seen[n:])), 'no packets after Reset')
            after = [p for p in seen[n:] if p.token[1] == 1]
            self.assertEqual(after[0].output['squat'] + after[0].output['pushup'], 0)
            self.assertEqual(after[0].output['plank_total'], 0)
            # Stop: worker reaped, source released, controls restored.
            w.halt()
            self.assertTrue(self.until(lambda: w.worker is None), 'worker not reaped after Stop')
            receipt = w.receipts[-1]
            self.assertIsNone(receipt['error']); self.assertTrue(receipt['released']); self.assertGreaterEqual(receipt['resets'], 1)
            self.assertTrue(w.start.isEnabled()); self.assertFalse(w.stop.isEnabled())
            # Stale packet after Stop is ignored.
            count = w.rendered; w.render(seen[-1]); self.assertEqual(w.rendered, count)
        finally:
            if w.worker:
                w.halt(); self.until(lambda: w.worker is None, 15)
            w.close(); self.app.processEvents()

    def test_source_change_stops_session(self):
        w = self.Window(self.loaded, self.bundle)
        try:
            w.begin(spec=dict(recording=w.sources.itemData(1)), pace=False)
            self.assertTrue(self.until(lambda: w.rendered >= 3))
            w.sources.setCurrentIndex(2)  # changing the source halts the running session
            self.assertTrue(self.until(lambda: w.worker is None))
            self.assertIsNone(w.latest)
            self.assertIsNone(w.receipts[-1]['error'])
        finally:
            if w.worker:
                w.halt(); self.until(lambda: w.worker is None, 15)
            w.close(); self.app.processEvents()

    def test_source_runs_to_end(self):
        w = self.Window(self.loaded, self.bundle)
        try:
            w.begin(spec=dict(recording=w.sources.itemData(1)), limit=0, pace=False)
            self.assertTrue(self.until(lambda: w.worker is None, 120), 'session did not finish at end of source')
            r = w.receipts[-1]
            self.assertIsNone(r['error']); self.assertEqual(r['frames'], 400); self.assertTrue(r['released'])
        finally:
            w.close(); self.app.processEvents()


if __name__ == '__main__':
    unittest.main()
