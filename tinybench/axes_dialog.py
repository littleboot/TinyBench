"""Per-quantity display limits for frequency-domain plots."""
import math
import tkinter as tk
from tkinter import ttk, messagebox


def bounds(low, high):
    if not low.strip() and not high.strip():
        return None
    try:
        a, b = float(low), float(high)
    except ValueError:
        raise ValueError('Enter both limits, or leave both blank for Auto.') from None
    if not all(map(math.isfinite, (a, b))) or a >= b:
        raise ValueError('Limits must be finite and the minimum must be below the maximum.')
    return a, b


def configure(bench):
    win = tk.Toplevel(bench.root); win.title('Axis scaling'); win.transient(bench.root); win.grab_set()
    box = ttk.Frame(win, padding=14); box.pack()
    ttk.Label(box,text='Leave both limits blank for automatic scaling.').grid(row=0,columnspan=3)
    for i, label in enumerate(('Axis','Minimum','Maximum')):
        ttk.Label(box,text=label).grid(row=1,column=i)
    entries = {}
    current = {'Frequency (MHz)': bench.mag.get_xlim(), bench.ylabel: bench.mag.get_ylim(),
               bench.phase.get_ylabel(): bench.phase.get_ylim()}
    for row,key in enumerate(current,2):
        ttk.Label(box,text=key).grid(row=row,column=0,sticky='w')
        entries[key] = []
        for col,val in enumerate(current[key],1):
            v = tk.StringVar(value=format(val,'.12g')); entries[key].append(v)
            ttk.Entry(box,textvariable=v,width=12).grid(row=row,column=col,padx=3,pady=2)
    def apply(auto=False):
        try:
            limits = {k: None if auto else bounds(a.get(),b.get()) for k,(a,b) in entries.items()}
        except ValueError as exc:
            messagebox.showerror('Invalid axis limits',str(exc),parent=win); return
        for k,v in limits.items():
            if v is None: bench.axis_limits.pop(k,None)
            else: bench.axis_limits[k] = v
        bench.draw(); win.destroy()
    ttk.Button(box,text='Auto for these axes',command=lambda:apply(True)).grid(row=5,column=0)
    ttk.Button(box,text='Apply',command=apply).grid(row=5,column=2)
