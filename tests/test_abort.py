from tempfile import TemporaryDirectory
import tkinter as tk
import unittest
from threading import Event
from time import monotonic
from unittest.mock import patch
from tinybench.__main__ import Bench
from tinybench.device import SweepAborted


class AbortTests(unittest.TestCase):
    def test_abort_waiting_continuous_sweep_then_scan_again(self):
        self.enterContext(patch.dict('os.environ', LOCALAPPDATA=self.enterContext(TemporaryDirectory())))
        root = tk.Tk(); root.withdraw(); bench = Bench(root)
        self.addCleanup(bench.close)
        bench.port.set('Simulator')
        started = Event()
        def stalled(*args, cancel, **kwargs):
            started.set()
            if cancel.wait(2): raise SweepAborted()
            raise AssertionError('Abort did not reach acquisition worker')
        def wait_idle():
            deadline = monotonic()+3
            while bench.busy and monotonic()<deadline: root.update()
            self.assertFalse(bench.busy)
        with patch('tinybench.__main__.acquire', side_effect=stalled):
            bench.scan(repeat=True); self.assertTrue(started.wait(1))
            bench.abort_button.invoke(); wait_idle()
        self.assertIn('aborted', bench.status.get())
        self.assertFalse(bench.traces); self.assertFalse(bench.repeating)
        bench.run.invoke(); wait_idle(); self.assertEqual(len(bench.traces), 1)
