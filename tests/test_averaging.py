import unittest
from tinybench.averaging import SweepAverage


class AverageTests(unittest.TestCase):
    def test_complex_mean_and_scatter(self):
        avg = SweepAverage(2)
        avg.add([1+2j,3j]); self.assertIsNone(avg.rms_counts)
        avg.add([3+4j,3j]); self.assertEqual(avg.mean,[2+3j,3j])
        self.assertAlmostEqual(avg.rms_counts,2**.5)

    def test_bad_grid_does_not_change_average(self):
        avg = SweepAverage(2)
        with self.assertRaises(ValueError): avg.add([1j])
        self.assertEqual(avg.count,0)
