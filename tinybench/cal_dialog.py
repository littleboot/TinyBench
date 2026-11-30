"""Modal calibration controls. Each draft is isolated from active measurements."""
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

from . import library
from .calibration import Calibration
from .device import temperature_c

STANDARDS = ('Open', 'Short', 'Load')


class Capture:
    def __init__(self, bench, key):
        self.bench, self.key = bench, key
        self.samples = {}
        self.window = tk.Toplevel(bench.root)
        self.window.title('Capture calibration standards')
        self.window.transient(bench.root); self.window.grab_set()
        body = ttk.Frame(self.window,padding=16); body.pack()
        source, spec = key
        ttk.Label(body,text=f'{source}  |  {spec.start/1e6:g}-{spec.stop/1e6:g} MHz  |  {spec.points} points').pack()
        ttk.Label(body,text='Connect a standard at the antenna plane, then click its button.\nCapture in any order. Click again to replace that reading.').pack(pady=8)
        self.buttons = {s: ttk.Button(body, text=f'Capture {s}', command=lambda s=s: self.capture(s)) for s in STANDARDS}
        for btn in self.buttons.values(): btn.pack(fill='x', pady=2)
        self.apply = ttk.Button(body,text='Save and activate',command=self.save,state='disabled'); self.apply.pack(pady=8)
        self.window.protocol('WM_DELETE_WINDOW', self.cancel)

    def cancel(self):
        if not self.bench.busy: self.window.destroy()

    def capture(self, standard):
        if self.bench.busy: return
        def received(values):
            self.samples[standard] = values
            self.buttons[standard].configure(text=f'{standard}: captured (click to retake)')
            if len(self.samples)==3: self.apply.configure(state='normal')
        self.bench.start_job(self.key, standard, received)

    def save(self):
        if self.bench.busy or len(self.samples)!=3: return
        try:
            cal = Calibration.solve(*(self.samples[s] for s in STANDARDS))
            origin = 'simulator' if self.key[0]=='Simulator' else 'device'
            try: temp = temperature_c(self.key[0])
            except OSError:
                origin = 'manual'
                temp = simpledialog.askfloat('Temperature unavailable','Enter calibration temperature (C), or cancel to retry:',parent=self.window)
                if temp is None: return
            path = library.save(self.bench.folder,self.key,cal,temp,origin)
        except (ValueError,OSError) as exc:
            messagebox.showerror('Cannot save calibration',str(exc),parent=self.window); return
        self.bench.calibrations[self.key] = cal
        self.bench.update_cal_state(); self.bench.status.set(f'Calibration saved: {path.name}')
        self.window.destroy()


def browse(bench):
    win = tk.Toplevel(bench.root); win.title('Stored calibrations'); win.transient(bench.root); win.grab_set()
    ttk.Label(win,text='Select a profile, then load it on the matching port and sweep grid.').pack(padx=10,pady=8)
    listing = tk.Listbox(win,width=72,height=12,exportselection=False); listing.pack(fill='both',expand=True)
    paths = sorted(bench.folder.glob('OSL_*.json'), reverse=True)
    for path in paths: listing.insert('end', path.name)
    detail = tk.StringVar(value='No stored calibrations yet.' if not paths else 'Select a saved calibration.')
    ttk.Label(win,textvariable=detail).pack()
    def selected(_=None):
        if not listing.curselection(): return
        path = paths[listing.curselection()[0]]
        try: key, cal = library.load(path)
        except (ValueError,OSError) as exc:
            detail.set(str(exc)); return
        port,spec = key
        detail.set(f'{port} | {spec.start/1e6:g}-{spec.stop/1e6:g} MHz | {spec.points} points | Reflection')
        return key,cal
    def activate():
        item = selected()
        if not item: return
        key,cal = item
        try: matched = key == bench.settings()
        except (ValueError,OverflowError): matched = False
        if not matched:
            messagebox.showwarning('Different setup','Select the source, Reflection mode and sweep grid shown in the library before loading.',parent=win); return
        bench.calibrations[key] = cal; bench.update_cal_state(); bench.status.set(f'Loaded {paths[listing.curselection()[0]].name}'); win.destroy()
    listing.bind('<<ListboxSelect>>', selected)
    ttk.Button(win,text='Load selected calibration',command=activate).pack(pady=8)
