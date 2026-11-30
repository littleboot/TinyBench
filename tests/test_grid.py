import unittest
from tinybench.device import Sweep


class GridTests(unittest.TestCase):
    def test_exact_step(self):
        s = Sweep.from_step(2_000_000_000,3_000_000_000,500_000,'Reflection')
        self.assertEqual(s.points,2001)
        self.assertEqual(s.frequencies()[-1],s.stop)

    def test_step_rejections(self):
        for step in (0,-10,11,300_000,100_000):
            with self.subTest(step=step), self.assertRaises(ValueError):
                Sweep.from_step(2_000_000_000,3_000_000_000,step,'Reflection')

    def test_narrow_maximum(self):
        s = Sweep.densest(1_000_000,1_000_100,'Reflection')
        self.assertEqual(s.points,11)
