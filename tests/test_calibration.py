import unittest
from tinybench.calibration import Calibration, db, vswr


class CalibrationTests(unittest.TestCase):
    def test_inverse_error_model(self):
        def measure(g):
            return 320+200j + (45000-1200j)*g/(1-(.12+.05j)*g)
        cal = Calibration.solve(*([measure(g)] for g in (1, -1, 0)))
        for g in (0, 1, -1, .34-.6j):
            self.assertAlmostEqual(cal.correct([measure(g)])[0], g)

    def test_bad_standards(self):
        with self.assertRaises(ValueError):
            Calibration.solve([1], [1], [0])

    def test_metrics(self):
        self.assertAlmostEqual(db(.1), -20)
        self.assertEqual(vswr(.5), 3)
