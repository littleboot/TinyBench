"""Configure independent automatic checks for the currently selected trace."""
import math
import tkinter as tk
from tkinter import ttk, messagebox
from . import theme
from .calibration import vswr
from .checks import Rule, MODES, PRESETS


def result_color(result):
    if result.startswith('PASS:'): return '#4ade80'
    if result.startswith('FAIL:'): return '#f87171'
    return theme.TEXT


def plot_limits(ax, rules, metric, trace, reference):
    """Draw only thresholds expressed in the units of the displayed trace."""
    if not trace or not rules: return
    (_, spec), cal, _, _ = trace
    transmission = spec.mode == 'Transmission'
    if transmission:
        if (metric != 'Difference to reference' or not reference or reference is trace
                or reference[:2] != trace[:2]): return
    elif not cal or metric not in ('Magnitude', 'VSWR'):
        return

    edges = set()
    lines = {}
    for rule in rules:
        if (rule.mode == MODES[2]) != transmission: continue
        if rule.low < 1 or rule.high > 3000: continue
        if rule.high < spec.start/1e6 or rule.low > spec.stop/1e6: continue
        edges.update((rule.low, rule.high))
        level = vswr(10**(-rule.limit/20)) if metric == 'VSWR' else -rule.limit
        if not math.isfinite(level): continue
        key = (rule.low, rule.high, level)
        if rule.mode == MODES[1]:
            lines[key] = f' | min matched BW {rule.width:g} MHz'
        else:
            lines.setdefault(key, '')

    style = dict(color='#ffdf66', linestyle='--', linewidth=1, zorder=1.8)
    for edge in sorted(edges):
        ax.axvline(edge, **style)
    for (low, high, level), bandwidth in lines.items():
        value = f'VSWR {level:.3g}' if metric == 'VSWR' else f'{level:g} dB'
        direction = 'Min' if transmission else 'Max'
        ax.plot([low, high], [level, level], label=f'{direction} {value}{bandwidth}', **style)


def configure(bench):
    win = tk.Toplevel(bench.root); win.title('Automatic checks'); win.transient(bench.root); win.grab_set()
    box = ttk.Frame(win,padding=14); box.pack()
    band = tk.StringVar(value=bench.check_band)
    picker = ttk.Combobox(box,textvariable=band,values=list(PRESETS),state='readonly',width=35)
    picker.grid(row=0,column=0,columnspan=3,sticky='ew')
    def field(row,col,label,value):
        ttk.Label(box,text=label).grid(row=row,column=col,sticky='w')
        var = tk.StringVar(value=str(value)); ttk.Entry(box,textvariable=var,width=16).grid(row=row+1,column=col); return var
    lo = field(1,0,'Start MHz',bench.check_limits[0]); hi = field(1,1,'Stop MHz',bench.check_limits[1])
    def preset(_):
        a,b = PRESETS[band.get()]; lo.set(a); hi.set(b); width.set(b-a)
    picker.bind('<<ComboboxSelected>>',preset)
    switches = []
    for i,mode in enumerate(MODES):
        var = tk.BooleanVar(value=any(r.mode==mode for r in bench.rules)); switches.append(var)
        ttk.Checkbutton(box,text=mode,variable=var).grid(row=3+i,column=0,columnspan=3,sticky='w')
    match = field(6,0,'Min return loss (dB)',bench.check_limits[2]); width = field(6,1,'Min bandwidth (MHz)',bench.check_limits[3]); loss = field(6,2,'Max insertion loss (dB)',bench.check_limits[4])
    def apply():
        try:
            a,b,m,w,l = map(float,(lo.get(),hi.get(),match.get(),width.get(),loss.get()))
            rules = [Rule(mode,a,b,l if i==2 else m,w) for i,mode in enumerate(MODES) if switches[i].get()]
        except ValueError as exc:
            messagebox.showerror('Invalid limits',str(exc),parent=win); return
        bench.check_band = band.get(); bench.check_limits = (a,b,m,w,l); bench.rules = rules
        bench.draw(); win.destroy()
    ttk.Label(box,text='5 GHz is outside the Tiny hardware range. Presets do not change the sweep.').grid(row=8,column=0,columnspan=3,pady=8)
    ttk.Button(box,text='Apply checks',command=apply).grid(row=9,column=0,columnspan=3)
