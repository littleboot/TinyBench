import unittest
from tinybench.checks import MODES, Rule
from tinybench.device import Sweep


class CheckTests(unittest.TestCase):
    def trace(self,values,mode='Reflection'):
        return (('Simulator',Sweep(2400000000,2500000000,len(values),mode)), 'osl' if mode=='Reflection' else None,values,values)

    def test_reflection_and_disjoint_match(self):
        trace = self.trace([.1,.1,.8,.1,.1])
        for mode in MODES[:2]:
            self.assertTrue(Rule(mode,2400,2500,10,60).evaluate(trace,None).startswith('FAIL'))
        self.assertTrue(Rule(MODES[1],2400,2500,10,25).evaluate(trace,None).startswith('PASS'))

    def test_loss_needs_separate_reference(self):
        rule = Rule(MODES[2],2400,2500,3,100)
        ref = self.trace([2,2],'Transmission'); dut = self.trace([1,1],'Transmission')
        self.assertTrue(rule.evaluate(dut,ref).startswith('FAIL'))
        self.assertTrue(rule.evaluate(ref,ref).startswith('Needs'))

    def test_band_coverage(self):
        trace = self.trace([.1,.1])
        for low,high,expected in [(2390,2500,'Incomplete'),(5150,5250,'Unsupported'),(2400,2500,'PASS')]:
            self.assertTrue(Rule(MODES[0],low,high,10,10).evaluate(trace,None).startswith(expected))
