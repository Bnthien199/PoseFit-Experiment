"""H30 RepCounter / PlankTimer / recognizer safeguards on synthetic inputs.

Ported unchanged in logic from the project's H31.7 functional verification suite
(Safety47, 24 tests). These are synthetic engineering checks, not human ground truth.
One test documents a KNOWN H30 DEFECT and is marked expectedFailure, exactly as it
failed in H31.7 (71/72): an unsupported straight-arm hold labelled "plank" can gain
about 2 s of Forearm Plank credit. The defect is intentionally not fixed in H30.
"""
import unittest
from types import SimpleNamespace

import numpy as np

from _h30 import runtime


def support(kind='forearm', visibility=1.):
    points = {11: (.25, .35), 13: (.25, .55), 15: ((.45, .55) if kind == 'forearm' else (.25, .75)),
              23: (.55, .35), 25: (.80, .35), 27: (.95, .35)}
    lm = [SimpleNamespace(x=.5, y=.5, z=0., visibility=.1) for _ in range(33)]
    for j, (x, y) in points.items():
        lm[j] = SimpleNamespace(x=x, y=y, z=0., visibility=visibility)
    return lm, np.array([[p.x, p.y, p.z] for p in lm])


class RepCounterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r, cls.bundle = runtime()

    def counter(self, ex):
        return self.r.RepCounter(110 if ex == 'squat' else 100, 150)

    def seq(self, c, angles):
        for i, a in enumerate(angles):
            c.update(a, i * .05)

    def test_squat_full_cycle(self):
        c = self.counter('squat'); self.seq(c, [170] * 5 + [80] * 10 + [170] * 5); self.assertEqual(c.count, 1)

    def test_pushup_full_cycle(self):
        c = self.counter('pushup'); self.seq(c, [170] * 5 + [80] * 10 + [170] * 5); self.assertEqual(c.count, 1)

    def test_squat_partial_bottom_only(self):
        c = self.counter('squat'); self.seq(c, [80] * 20 + [170] * 5); self.assertEqual(c.count, 0)

    def test_pushup_partial_bottom_only(self):
        c = self.counter('pushup'); self.seq(c, [80] * 20 + [170] * 5); self.assertEqual(c.count, 0)

    def test_incomplete_no_top_return(self):
        for ex in ('squat', 'pushup'):
            c = self.counter(ex); self.seq(c, [170] * 5 + [80] * 20); self.assertEqual(c.count, 0)

    def test_reset_cancels_pending_cycle(self):
        c = self.counter('squat'); self.seq(c, [170] * 5 + [80] * 10); c.reset_motion()
        for t in np.arange(1., 1.5, .05):
            c.update(170, float(t))
        self.assertEqual(c.count, 0)

    def test_missing_angle_no_dwell_credit(self):
        c = self.counter('pushup'); self.seq(c, [170] * 5 + [None] * 20 + [80] * 2); self.assertEqual(c.count, 0)

    def test_long_gap_cancels_cycle(self):
        c = self.counter('squat'); self.seq(c, [170] * 5 + [80] * 10); c.update(170, 2.); c.update(170, 2.15)
        self.assertEqual(c.count, 0)


class PlankTimerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r, cls.bundle = runtime()

    def timer_sequence(self):
        t = self.r.PlankTimer(); sig = np.zeros(8)
        for x in np.arange(0, 2.05, .05):
            t.update(True, float(x), sig)
        return t, sig

    def test_timer_settle_excludes_preparation(self):
        t, sig = self.timer_sequence(); self.assertAlmostEqual(t.total, 1., places=8)

    def test_timer_invalid_pauses_without_credit(self):
        t, sig = self.timer_sequence(); before = t.total; t.update(False, 2.05, sig)
        self.assertEqual(t.total, before); self.assertFalse(t.active)

    def test_timer_gap_not_accumulated(self):
        t, sig = self.timer_sequence(); before = t.total; t.update(True, 2.4, sig)
        self.assertEqual(t.total, before); self.assertFalse(t.active)

    def test_timer_bad_signature(self):
        t, sig = self.timer_sequence(); before = t.total; t.update(True, 2.05, np.zeros(7))
        self.assertEqual(t.total, before); self.assertFalse(t.active)

    def test_timer_nan_timestamp(self):
        t, sig = self.timer_sequence(); before = t.total; t.update(True, float('nan'), sig)
        self.assertEqual(t.total, before); self.assertFalse(t.active)

    def test_timer_regressing_timestamp(self):
        t, sig = self.timer_sequence(); before = t.total; t.update(True, 1.5, sig)
        self.assertEqual(t.total, before); self.assertFalse(t.active)

    def test_timer_motion_invalidates_continuity(self):
        t, sig = self.timer_sequence(); before = t.total; t.update(True, 2.05, sig + .04)
        self.assertEqual(t.total, before); self.assertFalse(t.active)


class RecognizerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r, cls.bundle = runtime()

    def recognizer(self):
        from runtime24 import Recognizer
        return Recognizer(self.r, 'CANDIDATE_A', self.bundle)

    def hold(self, e, kind='forearm', label='Unknown', vis=1., start=0):
        lm, w = support(kind, vis); out = []
        for i in range(61):
            out.append(e.update(lm, 1000, 1000, label, .99, start + i * .05, w))
        return out

    def test_forearm_support_activates(self):
        e = self.recognizer(); o = self.hold(e)
        self.assertGreater(o[-1]['plank_total'], 0); self.assertTrue(o[-1]['forearm_prehold_active'])

    def test_low_visibility_never_starts(self):
        e = self.recognizer(); o = self.hold(e, label='plank', vis=.49); self.assertEqual(o[-1]['plank_total'], 0)

    def test_nopose_pauses(self):
        e = self.recognizer(); self.hold(e); before = e.t.plank.total
        e.update(None, 1000, 1000, 'No Pose', 0., 3.05, None)
        self.assertEqual(e.t.plank.total, before); self.assertFalse(e.t.plank.active)

    def test_suspend_clears_temporal_state(self):
        e = self.recognizer(); self.hold(e); before = e.t.plank.total; e.suspend()
        self.assertFalse(e.t.plank.active); self.assertEqual(e.t.plank.total, before)

    def test_full_reset_clears_totals(self):
        e = self.recognizer(); self.hold(e); e.reset()
        self.assertEqual(e.t.plank.total, 0); self.assertEqual(e.t.squat.count, 0); self.assertEqual(e.t.pushup.count, 0)

    def test_exercise_transition_cancels_squat(self):
        e = self.r.Tracker(); body = {'squat': dict(angle=170, side=11, posture=True), 'pushup': None, 'plank': None}
        for i in range(5):
            e.update(body, 'squat', i * .05)
        body['squat']['angle'] = 80
        for i in range(5, 15):
            e.update(body, 'squat', i * .05)
        e.update(body, 'pushup', .8)
        self.assertNotEqual(e.squat.state, 'DOWN'); self.assertEqual(e.squat.count, 0)

    def test_static_extended_support_no_false_rep(self):
        e = self.recognizer(); o = self.hold(e, 'extended', 'pushup')
        self.assertEqual(o[-1]['pushup'], 0); self.assertEqual(o[-1]['plank_total'], 0)

    def test_H30_duplicate_timestamp_rejected(self):
        e = self.recognizer(); lm, w = support(); e.update(lm, 1000, 1000, 'Unknown', .2, 0., w)
        with self.assertRaises(ValueError):
            e.update(lm, 1000, 1000, 'Unknown', .2, 0., w)

    @unittest.expectedFailure
    def test_KNOWN_DEFECT_unsupported_extended_support_must_not_be_forearm(self):
        """Known H30 limitation (H31.7): ~2 s unsupported credit. Kept as documented failure."""
        e = self.recognizer(); o = self.hold(e, 'extended', 'plank')
        self.assertFalse(o[-1]['forearm_prehold_active'])
        self.assertEqual(o[-1]['plank_total'], 0.)


if __name__ == '__main__':
    unittest.main()
