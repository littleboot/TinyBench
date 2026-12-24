import json
from tempfile import TemporaryDirectory
import tkinter as tk
import unittest
from unittest.mock import patch

from tinybench import library
from tinybench.__main__ import Bench
from tinybench.calibration import Calibration
from tinybench.device import Sweep


class StartupTests(unittest.TestCase):
    def test_latest_valid_calibration_and_persisted_opt_out(self):
        base = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict('os.environ', LOCALAPPDATA=base))
        folder = library.library_path()
        self.assertIsNone(library.load_latest(folder))
        key = 'Simulator', Sweep(100_000_000, 200_000_000, 2, 'Reflection')
        cal = Calibration.solve([1, 1], [-1, -1], [0, 0])
        path = library.save(folder, key, cal, 25, 'simulator')
        older = json.loads(path.read_text())
        older.update(created='2001-01-01T00:00:00+00:00', source='COM1')
        (folder / 'OSL_older.json').write_text(json.dumps(older))
        (folder / 'OSL_broken.json').write_text('{')

        root = tk.Tk(); root.withdraw()
        app = Bench(root)
        try:
            self.assertTrue(app.autoload.get())
            self.assertEqual(app.settings(), key)
            self.assertEqual(app.calibrations[key], cal)
            app.autoload.set(False)
            app.save_preferences()
        finally:
            app.close()

        root = tk.Tk(); root.withdraw()
        app = Bench(root)
        self.addCleanup(app.close)
        self.assertFalse(app.autoload.get())
        self.assertFalse(app.calibrations)
        self.assertEqual(app.grid_mode.get(), 'Max accuracy')
