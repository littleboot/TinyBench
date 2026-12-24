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

    def test_live_calibration_uses_only_completed_sweeps_for_average(self):
        self.enterContext(patch.dict('os.environ', LOCALAPPDATA=self.enterContext(TemporaryDirectory())))
        root = tk.Tk(); root.withdraw(); bench = Bench(root)
        self.addCleanup(bench.close)
        bench.port.set('Simulator')
        bench.metric.set('Smith chart'); bench.draw()
        draft = bench.calibrate(); draft.repeats.set('2')
        n = draft.key[1].points
        with patch.object(bench, 'start_job') as job, patch('tinybench.cal_dialog.messagebox.showinfo'):
            draft.capture('Open')
            job.call_args.kwargs['preview']([1j, 1j])
            live, mean = bench.phase.lines
            self.assertEqual(list(live.get_ydata()), [90, 90])
            self.assertEqual(len(mean.get_ydata()), 0)
            job.call_args.args[2]([1j]*n)
            job.call_args.kwargs['preview']([1, 1])
            self.assertEqual(list(live.get_ydata()), [0, 0])
            self.assertEqual(list(mean.get_ydata()), [90]*n)
            self.assertIn('Open | Sweep 2/2', bench.mag.get_title(loc='left'))
            job.call_args.args[2]([1]*n)
            self.assertEqual(list(mean.get_ydata()), [45]*n)
            draft.capture('Short')
            self.assertEqual(len(mean.get_ydata()), 0)
        draft.cancel()
        root.update_idletasks()
        self.assertTrue(bench.smith_ax.get_visible())
        self.assertFalse(bench.traces)

    def test_short_stuck_closing_port_keeps_open_and_allows_retry(self):
        from threading import Event
        self.enterContext(patch.dict('os.environ', LOCALAPPDATA=self.enterContext(TemporaryDirectory())))
        root = tk.Tk(); root.withdraw(); bench = Bench(root)
        self.addCleanup(bench.close)
        bench.port.set('Simulator')
        bench.thermal_due = float('inf')
        self.enterContext(patch('tinybench.cal_dialog.messagebox.showinfo'))
        draft = bench.calibrate(); draft.repeats.set('1')

        def capture(name):
            draft.capture(name)
            deadline = monotonic()+3
            while bench.busy and monotonic()<deadline: root.update()
            self.assertFalse(bench.busy)

        capture('Open')
        opened = draft.samples['Open']
        release = Event()
        self.addCleanup(release.set)
        def stuck(*args, **kwargs):
            result = acquire(*args, **kwargs)
            release.wait(5)  # Simulate CloseHandle hanging after the final sample.
            return result

        with patch('tinybench.__main__.acquire', side_effect=stuck) as job, \
             patch('tinybench.__main__.sweep_timeout', return_value=0.2):
            capture('Short')
            self.assertIn('timed out', draft.feedback.get())
            self.assertFalse(draft.buttons['Short'].instate(['disabled']))
            capture('Short')
            self.assertIn('still blocked', draft.feedback.get())
            job.assert_called_once()
            release.set()
            bench.device.pending.result(timeout=1)
        self.assertNotIn('Short', draft.samples)
        capture('Short')
        self.assertIs(draft.samples['Open'], opened)
        self.assertIn('Short', draft.samples)
        draft.cancel()
        root.update_idletasks()
