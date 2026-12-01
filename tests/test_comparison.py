import tkinter as tk
import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from tinybench import library
from time import monotonic
from tinybench.__main__ import Bench


class ComparisonTests(unittest.TestCase):
    def test_simulated_comparison(self):
        root = tk.Tk()
        root.withdraw()
        app = Bench(root)
        self.addCleanup(app.close)
        spec = app.settings()[1]
        self.assertEqual((spec.start, spec.stop), (2_000_000_000, 3_000_000_000))
        def wait():
            deadline = monotonic()+10
            while app.busy and monotonic()<deadline:
                root.update()
            self.assertFalse(app.busy)
        app.port.set('Simulator')
        folder = TemporaryDirectory(); self.addCleanup(folder.cleanup)
        app.folder = Path(folder.name)
        self.assertEqual(app.grid_mode.get(), 'Max accuracy')
        self.assertEqual((app.points.get(),app.step.get()),('2001','500'))
        app.scan(); wait(); app.metric.set('Smith chart'); app.draw()
        self.assertTrue(any('2001 points' in t.get_text() for t in app.smith_ax.texts))
        app.remove()
        alerts = self.enterContext(patch('tinybench.cal_dialog.messagebox.showinfo'))
        draft = app.calibrate()
        draft.repeats.set('1')
        for standard in ('Load','Open','Open','Short'):
            draft.capture(standard); wait()
        self.assertEqual(alerts.call_count,4)
        self.assertIn('Save and activate',alerts.call_args.args[1])
        draft.save()
        path, = app.folder.glob('*.json')
        self.assertIn('25.0C',path.name)
        key, cal = library.load(path)
        self.assertEqual(cal,app.calibrations[key])
        self.assertIn(app.settings(),app.calibrations)
        app.scan(); wait(); app.set_reference(); app.scan(); wait()
        app.metric.set('Difference to reference')
        rows = list(app.series())
        self.assertEqual(len(rows),2)
        self.assertAlmostEqual(max(map(abs,rows[0][2])),0)
        self.assertGreater(max(map(abs,rows[1][2])),1)
        app.metric.set('Smith chart'); app.draw(); app.canvas.draw()
        self.assertTrue(app.smith_ax.get_visible()); self.assertFalse(app.mag.get_visible())
        self.assertEqual(len(app.smith_ax.get_legend().texts),2)
        self.assertEqual(len(app.smith_ax.lines[-1].get_xdata()),2001)
        app.metric.set('VSWR'); self.assertGreaterEqual(min(next(app.series())[2]),1)
        app.high.set('2500'); app.scan(); wait(); self.assertEqual(list(app.series()),[])
