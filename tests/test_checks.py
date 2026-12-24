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

    def test_results_and_limit_toggle(self):
        import tkinter as tk
        from tinybench.__main__ import Bench
        from tinybench import theme

        root = tk.Tk(); root.withdraw()
        app = Bench(root)
        self.addCleanup(app.close)
        self.addCleanup(root.update_idletasks)
        app.traces['dut'] = self.trace([.1,.1,.8,.1,.1])
        app.listing.insert('end', 'dut'); app.listing.selection_set(0)
        app.rules = [Rule(mode,2400,2500,10,25) for mode in MODES]
        app.draw()
        colors = [str(app.check_labels[m]['foreground']) for m in MODES]
        self.assertEqual(colors, ['#f87171', '#4ade80', theme.TEXT])
        self.assertEqual(len(app.mag.lines), 4)  # trace, two edges, shared threshold
        self.assertEqual(list(app.mag.lines[-1].get_ydata()), [-10, -10])
        self.assertIn('25 MHz', app.mag.lines[-1].get_label())
        self.assertEqual(len(app.phase.lines), 1)
        app.show_check_limits.set(False); app.draw()
        self.assertEqual(len(app.mag.lines), 1)
        self.assertEqual(colors, [str(app.check_labels[m]['foreground']) for m in MODES])
        app.show_check_limits.set(True); app.rules = []; app.draw()
        self.assertEqual(len(app.mag.lines), 1)
        self.assertFalse(any(label.winfo_manager() for label in app.check_labels.values()))

    def test_limit_units_and_compatibility(self):
        from matplotlib.figure import Figure
        from tinybench.check_dialog import plot_limits

        ax = Figure().subplots()
        reflection = self.trace([.1,.1])
        dut = self.trace([1,1], 'Transmission')
        ref = self.trace([2,2], 'Transmission')
        rules = [Rule(MODES[0],2410,2490,20,25), Rule(MODES[2],2410,2490,3,25)]
        plot_limits(ax, rules, 'Smith chart', reflection, None)
        plot_limits(ax, rules, 'Magnitude', dut, ref)
        plot_limits(ax, rules, 'Difference to reference', dut, dut)
        self.assertFalse(ax.lines)
        plot_limits(ax, rules, 'VSWR', reflection, None)
        self.assertAlmostEqual(ax.lines[-1].get_ydata()[0], 1.1/.9)
        ax.clear()
        plot_limits(ax, rules, 'Difference to reference', dut, ref)
        self.assertEqual(list(ax.lines[-1].get_xdata()), [2410,2490])
        self.assertEqual(list(ax.lines[-1].get_ydata()), [-3,-3])
