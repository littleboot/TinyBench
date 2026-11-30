import tkinter as tk
import unittest
from unittest.mock import patch
from time import monotonic
from tinybench.__main__ import Bench


class ComparisonTests(unittest.TestCase):
    def test_simulated_comparison(self):
        root = tk.Tk()
        root.withdraw()
        app = Bench(root)
        self.addCleanup(app.close)
        def wait():
            deadline = monotonic()+10
            while app.busy and monotonic()<deadline:
                root.update()
            self.assertFalse(app.busy)
        app.port.set('Simulator')
        with patch('tinybench.__main__.messagebox.askokcancel',return_value=True):
            app.calibrate(); wait()
        self.assertIn(app.settings(),app.calibrations)
        app.scan(); wait(); app.set_reference(); app.scan(); wait()
        app.metric.set('Difference to reference')
        rows = list(app.series())
        self.assertEqual(len(rows),2)
        self.assertAlmostEqual(max(map(abs,rows[0][2])),0)
        self.assertGreater(max(map(abs,rows[1][2])),1)
        app.metric.set('VSWR'); self.assertGreaterEqual(min(next(app.series())[2]),1)
        app.high.set('2500'); app.scan(); wait(); self.assertEqual(list(app.series()),[])
