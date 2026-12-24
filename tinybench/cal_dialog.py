"""Modal calibration controls. Each draft is isolated from active measurements."""
import tkinter as tk
from cmath import phase
from math import degrees, nan
from time import monotonic
from .averaging import SweepAverage
from tkinter import ttk, messagebox, simpledialog

from . import library
from .calibration import Calibration, db
from .device import DeviceStalled, temperature_c

STANDARDS = ('Open', 'Short', 'Load')


class CalibrationPlot:
    """Temporary raw detector view on the main measurement canvas."""
    def __init__(self, bench, spec):
        self.bench = bench
        self.x = [f / 1e6 for f in spec.frequencies()]
        bench.smith_ax.set_visible(False)
        bench.marker_data = None
        self.live, self.mean = [], []
        for ax, layout, label in zip((bench.mag, bench.phase), bench.dual_layout,
                                     ('Raw detector (dB re 1 count)', 'Phase (degrees)')):
            ax.clear()
            ax.set_visible(True)
            ax.set_subplotspec(layout)
            ax.set_xlim(self.x[0], self.x[-1])
            ax.set_ylabel(label)
            ax.grid(alpha=.32)
            self.live.append(ax.plot([], [], label='Live sweep', color='#50c9ff')[0])
            self.mean.append(ax.plot([], [], '--', label='Running average', color='#ffb454')[0])
        bench.mag.tick_params(labelbottom=False)
        bench.phase.set_xlabel('Frequency (MHz)')
        bench.mag.legend(loc='upper left', fontsize='small')

    def set_data(self, lines, values):
        x = self.x[:len(values)]
        lines[0].set_data(x, [db(z) for z in values])
        lines[1].set_data(x, [degrees(phase(z)) if z else nan for z in values])

    def show(self, standard, number, total, raw, average=None):
        self.set_data(self.live, raw)
        if average is not None:
            self.set_data(self.mean, average)
        self.bench.mag.set_title(f'Calibration: {standard} | Sweep {number}/{total}', loc='left')
        for ax in (self.bench.mag, self.bench.phase):
            ax.relim()
            ax.autoscale_view(scalex=False)
        self.bench.canvas.draw_idle()


class Capture:
    def __init__(self, bench, key):
        self.bench, self.key = bench, key
        self.samples = {}
        self.stats = {}
        self.stopping = False
        self.window = tk.Toplevel(bench.root)
        self.window.title('Capture calibration standards')
        self.window.transient(bench.root); self.window.grab_set()
        body = ttk.Frame(self.window,padding=16); body.pack()
        source, spec = key
        ttk.Label(body,text=f'{source}  |  {spec.start/1e6:g}-{spec.stop/1e6:g} MHz  |  {spec.points} points').pack()
        ttk.Label(body,text='Connect a standard at the antenna plane, then click its button.\nCapture in any order. Click again to replace that reading.').pack(pady=8)
        self.repeats = tk.StringVar(value='64' if bench.grid_mode.get()=='Max accuracy' else '16')
        ttk.Label(body,text='Sweeps to average per standard').pack()
        ttk.Label(body,textvariable=bench.thermal_text).pack(pady=3)
        self.selector = ttk.Combobox(body,textvariable=self.repeats,state='readonly',values=(1,4,8,16,32,64),width=8)
        self.selector.pack()
        self.feedback = tk.StringVar(value='0/3 standards ready. Connect any standard to begin.')
        ttk.Label(body,textvariable=self.feedback,wraplength=420).pack(pady=5)
        self.progress = ttk.Progressbar(body,mode='determinate',length=340); self.progress.pack(fill='x')
        self.buttons = {s: ttk.Button(body, text=f'Capture {s}', command=lambda s=s: self.capture(s)) for s in STANDARDS}
        for btn in self.buttons.values(): btn.pack(fill='x', pady=2)
        self.apply = ttk.Button(body,text='Save and activate',command=self.save,state='disabled'); self.apply.pack(pady=8)
        self.stop = ttk.Button(body,text='Stop after current sweep',command=self.request_stop,state='disabled')
        self.stop.pack()
        self.window.protocol('WM_DELETE_WINDOW', self.cancel)
        self.plot = None
        self.window.update_idletasks()
        canvas = bench.canvas.get_tk_widget()
        left = bench.root.winfo_rootx()
        self.window.geometry(f'+{max(0,left)}+{max(0,canvas.winfo_rooty())}')
        # Reserve only the dialog width that extends beyond the sidebar.
        overlap = max(0, self.window.winfo_reqwidth()+16-(canvas.winfo_rootx()-left))
        canvas.pack_configure(padx=(overlap, 0))
        self.window.bind('<Destroy>', self.restore)

    def restore(self, event):
        if event.widget is self.window and not self.bench.closing:
            self.bench.canvas.get_tk_widget().pack_configure(padx=0)
            if self.plot is not None:
                self.bench.draw()

    def cancel(self):
        if self.bench.busy: self.request_stop()
        else: self.window.destroy()

    def request_stop(self):
        self.stopping = True
        self.feedback.set('Stopping after this sweep. Previous captures will be kept.')
        self.stop.configure(state='disabled')

    def capture(self, standard):
        if self.bench.busy: return
        total = int(self.repeats.get())
        avg = SweepAverage(self.key[1].points)
        if self.plot is None:
            self.plot = CalibrationPlot(self.bench, self.key[1])
        self.plot.show(standard, 1, total, [], [])
        started = monotonic()
        retries = 0
        retry_total = 0
        self.stopping = False
        self.selector.configure(state='disabled')
        self.stop.configure(state='normal')
        self.apply.configure(state='disabled')
        for btn in self.buttons.values(): btn.configure(state='disabled')
        self.progress.configure(maximum=total,value=0)

        def finish(message):
            if self.stopping or avg.count < total:
                self.plot = None
                self.bench.draw()
            self.feedback.set(f'{len(self.samples)}/3 standards ready. {message}')
            for btn in self.buttons.values(): btn.configure(state='normal')
            self.selector.configure(state='readonly')
            self.stop.configure(state='disabled')
            if len(self.samples)==3: self.apply.configure(state='normal')

        def failed(error):
            nonlocal retries, retry_total
            if self.stopping:
                finish('Stopped. Partial average discarded.'); return
            if isinstance(error, DeviceStalled):
                finish(f'{standard} stopped. {error}'); return
            if retries >= 2:
                finish(f'{standard} stopped on sweep {avg.count+1}/{total} after 3 attempts: {error}. Check the cable and port before retrying.'); return
            retries += 1
            retry_total += 1
            preview([])
            run(error)

        def preview(raw):
            if not self.stopping:
                self.plot.show(standard, avg.count+1, total, raw)

        def run(error=None):
            eta = (monotonic()-started)*(total-avg.count)/avg.count if avg.count else None
            suffix = f' | about {eta:.0f} s left' if eta is not None else ''
            if error: suffix += f' | retry {retries}/2: {error}'
            self.feedback.set(f'{standard}: sweep {avg.count+1} of {total}{suffix}. Keep the standard connected.')
            self.bench.start_job(self.key, standard, received, failed, preview=preview)

        def received(values):
            nonlocal retries
            retries = 0
            if self.stopping:
                finish('Stopped. Partial average discarded.'); return
            avg.add(values)
            self.plot.show(standard, avg.count, total, values, avg.mean)
            self.progress.configure(value=avg.count)
            if avg.count < total:
                run(); return
            self.samples[standard] = avg.mean
            self.stats[standard] = dict(sweeps=total, rms_counts=avg.rms_counts, retries=retry_total)
            noise = f' | spread {avg.rms_counts:.2f} counts RMS' if total>1 else ''
            self.buttons[standard].configure(text=f'{standard}: {total} sweep(s){noise} (retake)')
            remaining = [name for name in STANDARDS if name not in self.samples]
            next_step = ('Next: connect ' + ' or '.join(remaining) + '.' if remaining
                         else 'All three standards are ready. Choose Save and activate.')
            finish(next_step)
            messagebox.showinfo('Calibration step complete',
                                f'{standard} capture complete ({total} sweeps).\n{next_step}',
                                parent=self.window)
        run()

    def save(self):
        if self.bench.busy or len(self.samples)!=3: return
        try:
            cal = Calibration.solve(*(self.samples[s] for s in STANDARDS))
            origin = 'simulator' if self.key[0]=='Simulator' else 'device'
            try: temp = self.bench.pool.submit(self.bench.device.run, 8, temperature_c, self.key[0]).result()
            except OSError:
                origin = 'manual'
                temp = simpledialog.askfloat('Temperature unavailable','Enter calibration temperature (C), or cancel to retry:',parent=self.window)
                if temp is None: return
            path = library.save(self.bench.folder,self.key,cal,temp,origin, capture_stats=self.stats)
        except (ValueError,OSError) as exc:
            messagebox.showerror('Cannot save calibration',str(exc),parent=self.window); return
        self.bench.calibrations[self.key] = cal
        self.bench.update_cal_state(); self.bench.status.set(f'Calibration saved: {path.name}')
        self.window.destroy()


def browse(bench):
    win = tk.Toplevel(bench.root)
    win.withdraw()
    win.title('Stored calibrations')
    win.transient(bench.root)
    body = ttk.Frame(win, padding=12)
    body.pack(fill='both', expand=True)
    ttk.Label(body, text='Loading a profile sets the source, Reflection mode and sweep grid.').pack(anchor='w', pady=(0, 8))
    frame = ttk.Frame(body)
    frame.pack(fill='both', expand=True)
    columns = [('Filename', 410), ('Source', 95), ('Frequency range (MHz)', 190),
               ('Points', 65), ('Temp (°C)', 85)]
    listing = ttk.Treeview(frame, columns=[c for c, _ in columns], show='headings', selectmode='browse')
    for col, width in columns:
        listing.heading(col, text=col, anchor='w')
        listing.column(col, width=width, anchor='w')
    scroll = ttk.Scrollbar(frame, command=listing.yview)
    scroll.pack(side='right', fill='y')
    listing.configure(yscrollcommand=scroll.set)
    listing.pack(fill='both', expand=True)

    errors = {}
    first_valid = None
    for path in sorted(bench.folder.glob('OSL_*.json'), reverse=True):
        try:
            (source, spec), temp = library.describe(path)
            values = (source, f'{spec.start / 1e6:.10g} – {spec.stop / 1e6:.10g}', spec.points, f'{temp:.1f}')
            first_valid = first_valid or path.name
        except (ValueError, OSError) as exc:
            errors[path.name] = str(exc)
            values = ('Unreadable', '—', '—', '—')
        listing.insert('', 'end', iid=path.name, values=(path.name, *values))

    detail = tk.StringVar(value='No stored calibrations yet.')
    ttk.Label(body, textvariable=detail).pack(anchor='w', pady=6)

    def activate():
        if not listing.selection():
            return
        name, = listing.selection()
        try:
            key, cal = library.load(bench.folder / name)
        except (ValueError, OSError) as exc:
            messagebox.showerror('Cannot load calibration', str(exc), parent=win)
            return
        bench.activate_calibration(name, key, cal)
        win.destroy()

    load = ttk.Button(body, text='Load selected calibration', command=activate, state='disabled')
    load.pack(anchor='e')
    rows = listing.get_children()

    def selected(_=None):
        if not rows:
            return
        if not listing.selection():
            listing.selection_set(listing.focus() or first_valid or rows[0])
        name, = listing.selection()
        listing.focus(name)
        detail.set(errors.get(name, f'Selected: {name}'))
        load.configure(state='disabled' if name in errors else 'normal')

    def double_click(event):
        if listing.identify_region(event.x, event.y) != 'cell':
            return
        row = listing.identify_row(event.y)
        if row:
            listing.selection_set(row)
            if row not in errors:
                activate()
        return 'break'

    listing.bind('<Double-Button-1>', double_click)
    listing.bind('<<TreeviewSelect>>', selected)
    selected()
    sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
    width, height = min(980, int(sw * .94)), min(500, int(sh * .8))
    win.geometry(f'{width}x{height}+{(sw-width)//2}+{(sh-height)//2}')
    win.deiconify()
    win.grab_set()
    listing.focus_set()
