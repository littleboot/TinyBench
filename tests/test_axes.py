import unittest
from tinybench.axes_dialog import bounds
from tinybench.calibration import db


class AxisTests(unittest.TestCase):
    def test_auto_and_negative_range(self):
        self.assertIsNone(bounds('', ''))
        self.assertEqual(bounds('-40','0'),(-40,0))

    def test_invalid_ranges(self):
        for a,b in [('', '4'), ('2','1'), ('1','1'), ('nan','3'), ('2','inf')]:
            with self.assertRaises(ValueError): bounds(a,b)

    def test_s11_sign(self):
        self.assertEqual(db(.1),-20)
        self.assertEqual(db(1),0)
        self.assertGreater(db(1.1),0)
