from tempfile import TemporaryDirectory
import tkinter as tk
import unittest
from unittest.mock import patch
from time import monotonic

from tinybench.__main__ import Bench
from tinybench.device import acquire


class CaptureRecoveryTests(unittest.TestCase):
    def test_incomplete_fourteenth_frame_is_retried_not_averaged(self):
        self.enterContext(patch.dict('os.environ', LOCALAPPDATA=self.enterContext(TemporaryDirectory())))
        root = tk.Tk(); root.withdraw(); bench = Bench(root)
        self.addCleanup(bench.close)
        bench.port.set('Simulator'); bench.grid_mode.set('Max accuracy')
        alerts = self.enterContext(patch('tinybench.cal_dialog.messagebox.showinfo'))
        draft = bench.calibrate(); draft.repeats.set('16')
        calls = 0
        def flaky(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 14: raise IOError('Incomplete sweep')
            return acquire(*args, **kwargs)
        with patch('tinybench.__main__.acquire',side_effect=flaky):
            draft.capture('Open'); deadline = monotonic()+10
            while bench.busy and monotonic()<deadline: root.update()
        alerts.assert_called_once()
        self.assertIn('Open capture complete',alerts.call_args.args[1])
        self.assertEqual(calls,17)
        self.assertEqual(draft.stats['Open']['sweeps'],16)
        self.assertEqual(draft.stats['Open']['retries'],1)
        self.assertEqual(len(draft.samples['Open']),2001)
