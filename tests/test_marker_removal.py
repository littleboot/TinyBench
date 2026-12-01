import tkinter as tk
import unittest

from tinybench.markers import Markers


class MarkerRemovalTests(unittest.TestCase):
    def test_repeated_removal_selects_previous_then_next(self):
        root = tk.Tk()
        self.addCleanup(root.destroy)
        root.withdraw()
        markers = Markers(root, lambda: None)
        for frequency in (100, 200, 300):
            markers.add(frequency, 'Sweep')
        markers.list.selection_set('M2')
        for expected in ('M1', 'M3', None):
            removed = markers.selected()
            markers.remove()
            self.assertNotIn(removed, markers.values)
            self.assertEqual(markers.selected(), expected)
