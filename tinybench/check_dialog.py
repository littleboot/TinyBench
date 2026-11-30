"""Configure independent automatic checks for the currently selected trace."""
import tkinter as tk
from tkinter import ttk, messagebox
from .checks import Rule, MODES, PRESETS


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
