import unittest
from tinybench.thermal import ThermalHistory


class ThermalTests(unittest.TestCase):
    def test_requires_full_minute_and_resets_after_gap(self):
        h = ThermalHistory()
        for t in range(0,60,5):
            self.assertIn('Collecting', h.record(t,35))
        self.assertIn('Stable',h.record(60,35.3))
        self.assertIn('Collecting',h.record(80,35.3))

    def test_midwindow_excursion_not_hidden_by_zero_delta(self):
        h = ThermalHistory()
        for t in range(0,61,5):
            text = h.record(t,36 if t==30 else 35)
        self.assertIn('Changing',text)
        self.assertIn('+0.0',text)
        for t in range(65,100,5): text = h.record(t,35)
        self.assertIn('Stable',text)
