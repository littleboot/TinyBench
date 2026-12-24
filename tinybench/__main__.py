"""TinyBench desktop workstation."""
import cmath
import csv
import json
import math
from threading import Event
from queue import Empty, SimpleQueue
from time import monotonic
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from tkinter import filedialog, messagebox, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.ticker import AutoLocator, AutoMinorLocator
from serial.tools.list_ports import comports

from . import axes_dialog, check_dialog, cal_dialog, library, smith, theme
from .calibration import db, vswr
from .device import DeviceGuard, DeviceStalled, sweep_timeout, SweepAborted, Sweep, acquire, temperature_c
from .markers import Markers
from .thermal import ThermalHistory


class FrequencyLocator(AutoLocator):
    """Label half steps when the frequency axis has enough horizontal space."""
    def __call__(self):
        ticks = super().__call__()
        if len(ticks) < 2: return ticks
        low, high = sorted(self.axis.get_view_interval())
        intervals = (high-low) / (ticks[1]-ticks[0])
        if 2*intervals > self.axis.get_tick_space(): return ticks
        return sorted([*ticks, *((ticks[:-1]+ticks[1:])/2)])


class Bench:
    def __init__(self, root):
        self.root = root
        theme.apply(root)
        root.title('TinyBench  /  miniVNA tiny')
        root.geometry('1050x690')
        root.state('zoomed')
        root.bind('<Escape>', lambda _: root.attributes('-fullscreen', False))
        root.bind('<F11>', lambda _: root.attributes('-fullscreen', not root.attributes('-fullscreen')))
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.device = DeviceGuard()
        self.traces = {}
        self.calibrations = {}
        self.folder = library.library_path()
        self.reference = None
        self.sequence = 0
        self.cancel = None
        self.busy = False
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.repeat_timer = None
        self.closing = False
        bar = ttk.Frame(root, padding=(8, 2))
        bar.pack(fill='x')
        self.preferences = self.folder.parent / 'settings.json'
        try:
            prefs = json.loads(self.preferences.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            prefs = {}
        enabled = not isinstance(prefs, dict) or prefs.get('autoload_calibration') is not False
        self.autoload = tk.BooleanVar(root, value=enabled)
        gear = ttk.Menubutton(bar, text='\u2699', width=2, style='Settings.TMenubutton')
        gear.pack(side='right', anchor='n', pady=4)
        menu = tk.Menu(gear, tearoff=False)
        menu.add_checkbutton(label='Load most recent calibration on startup',
                             variable=self.autoload, command=self.save_preferences)
        gear.configure(menu=menu)
        self.fields = {}
        def field(label, value, options=None):
            col = ttk.Frame(bar, padding=4)
            col.pack(side='left')
            ttk.Label(col, text=label).pack(anchor='w')
            var = tk.StringVar(value=value)
            if options is None:
                widget = ttk.Entry(col, textvariable=var, width=11)
            else:
                widget = ttk.Combobox(col, textvariable=var, width=14, values=options, state='readonly')
            widget.pack()
            self.fields[label] = widget
            return var
        self.port = field('Source', 'COM32', sorted({'COM32', *(p.device for p in comports())})+['Simulator'])
        self.mode = field('Measurement', 'Reflection', ['Reflection', 'Transmission'])
        self.low = field('Start / MHz', '2000')
        self.high = field('Stop / MHz', '3000')
        self.grid_mode = field('Grid', 'Max accuracy', ['Points','Step size','Max accuracy'])
        self.points = field('Points', '201')
        self.step = field('Step / kHz', '5000')
        self.thermal_text = tk.StringVar(value='Reading temperature...')
        readings = ttk.Frame(root, padding=(12, 0))
        readings.pack(fill='x')
        self.connection = ttk.Label(readings, font=('Segoe UI', 9, 'bold'))
        self.connection.pack(side='left')
        self.show_connection('Checking')
        ttk.Label(readings,textvariable=self.thermal_text,padding=(12,0)).pack(side='left')
        self.thermal_history = ThermalHistory()
        self.thermal_generation = 0
        self.thermal_future = None
        self.thermal_due = 0
        self.port.trace_add('write', self.reset_thermal)
        self.thermal_timer = root.after(100,self.poll_thermal)
        self.grid_note = tk.StringVar()
        ttk.Label(root,textvariable=self.grid_note,padding=(16,2)).pack(fill='x')
        controls = ttk.Frame(bar, padding=4)
        controls.pack(side='left', anchor='s')
        self.repeating = False
        self.run = ttk.Button(controls, text='Single sweep', width=17, command=self.scan)
        self.run.pack(fill='x')
        self.repeat_button = ttk.Button(controls, text='Continuous sweep', width=17, command=self.toggle_repeat)
        self.repeat_button.pack(fill='x', pady=(3,0))
        self.fig = Figure(layout='constrained')
        self.mag, self.phase = self.fig.subplots(2, sharex=True)
        self.smith_ax = self.fig.add_subplot(111); self.smith_ax.set_visible(False)
        self.canvas = FigureCanvasTkAgg(self.fig, root)
        footer = ttk.Frame(root, padding=8)
        footer.pack(side='bottom', fill='x')
        self.status = tk.StringVar(value='Ready. Choose Single sweep, or select Simulator to work offline.')
        ttk.Label(footer, textvariable=self.status).pack(side='left')
        panel = ttk.Frame(root, padding=8)
        panel.pack(side='left', fill='y')
        actions = ttk.Frame(root, padding=(4, 3))
        actions.pack(side='bottom', fill='x')
        ttk.Button(actions, text='Export plotted CSV', command=self.export).pack(side='right')
        self.abort_button = ttk.Button(actions, text='Abort sweep', command=self.abort_sweep, state='disabled')
        self.abort_button.pack(side='right', padx=6)
        self.preview = None
        self.cal_button = ttk.Button(panel, text='Calibrate: Open / Short / Load', command=self.calibrate)
        self.cal_button.pack(fill='x')
        ttk.Button(panel,text='Stored calibrations...',command=lambda: cal_dialog.browse(self)).pack(fill='x')
        self.cal_state = tk.StringVar()
        self.cal_label = ttk.Label(panel, textvariable=self.cal_state)
        self.cal_label.pack(anchor='w')
        for var in (self.port,self.mode,self.low,self.high,self.points,self.grid_mode,self.step):
            var.trace_add('write', lambda *_: self.update_cal_state())
        self.update_cal_state()
        ttk.Label(panel,text='Next measurement name').pack(anchor='w',pady=(14,0))
        self.name = tk.StringVar()
        ttk.Entry(panel,textvariable=self.name).pack(fill='x')
        ttk.Label(panel,text='Measurements').pack(anchor='w',pady=(12,0))
        self.listing = tk.Listbox(panel,width=27,height=9,exportselection=False)
        self.listing.pack(fill='x'); self.listing.bind('<<ListboxSelect>>', lambda _: self.draw())
        for label, fn in [('Set selected as reference', self.set_reference), ('Clear reference', self.clear_reference), ('Remove selected', self.remove)]:
            ttk.Button(panel,text=label,command=fn).pack(fill='x',pady=1)
        self.markers = Markers(panel, self.draw)
        self.canvas.mpl_connect('button_press_event', self.place_marker)
        self.metric = tk.StringVar(value='Magnitude')
        metric = ttk.Combobox(panel,state='readonly',textvariable=self.metric,values=['Magnitude','VSWR','Difference to reference','Smith chart'])
        metric.pack(fill='x',pady=6); metric.bind('<<ComboboxSelected>>',lambda _: self.draw())
        self.axis_limits = {}
        self.axes_button = ttk.Button(actions,text='Axis scaling...',command=lambda: axes_dialog.configure(self))
        self.axes_button.pack(side='right', padx=(0, 6))
        self.rules = []
        self.check_band = 'Wi-Fi 2.4 GHz'
        self.check_limits = (2400,2483.5,10,83.5,3)
        self.show_mag = tk.BooleanVar(value=True); self.show_phase = tk.BooleanVar(value=True)
        row = ttk.Frame(panel); row.pack()
        for name,var in [('S11 / magnitude',self.show_mag),('Phase',self.show_phase)]:
            ttk.Checkbutton(row,text=name,variable=var,command=self.draw).pack(side='left')
        ttk.Button(panel,text='Automatic checks...',command=lambda: check_dialog.configure(self)).pack(fill='x')
        self.show_check_limits = tk.BooleanVar(value=True)
        ttk.Checkbutton(panel, text='Show check limits', variable=self.show_check_limits,
                        command=self.draw).pack(anchor='w')
        results = ttk.Frame(footer)
        results.pack(side='right')
        self.check_labels = {mode: ttk.Label(results, wraplength=550) for mode in check_dialog.MODES}
        self.dual_layout = [ax.get_subplotspec() for ax in (self.mag,self.phase)]
        self.info = tk.StringVar()
        ttk.Label(panel,textvariable=self.info,wraplength=200).pack(anchor='w')
        self.canvas.get_tk_widget().pack(fill='both', expand=True)
        if self.autoload.get():
            latest = library.load_latest(self.folder)
            if latest:
                self.activate_calibration(*latest)
        self.draw()

    def save_preferences(self):
        try:
            self.preferences.parent.mkdir(parents=True, exist_ok=True)
            data = json.dumps({'autoload_calibration': self.autoload.get()})
            temp = self.preferences.with_suffix('.tmp')
            temp.write_text(data, encoding='utf-8')
            temp.replace(self.preferences)
        except OSError as exc:
            self.autoload.set(not self.autoload.get())
            messagebox.showerror('Cannot save settings', str(exc), parent=self.root)

    def activate_calibration(self, name, key, cal):
        source, spec = key
        for field, value in ((self.grid_mode, 'Points'), (self.port, source), (self.mode, spec.mode),
                             (self.low, str(spec.start / 1e6)), (self.high, str(spec.stop / 1e6)),
                             (self.points, str(spec.points))):
            if field.get() != value:
                field.set(value)
        self.calibrations[key] = cal
        self.update_cal_state()
        self.status.set(f'Loaded {name}')

    def show_connection(self, state):
        source = self.port.get()
        if source == 'Simulator':
            state = 'Offline simulator'
        colors = {'Connected': '#76dfad', 'Not responding': '#ffae85'}
        self.connection.configure(text=f'{state}  |  {source}' if source != 'Simulator' else state,
                                  foreground=colors.get(state, '#a8c9ef'))

    def toggle_repeat(self):
        if self.repeating:
            self.stop_repeat()
        elif not self.busy:
            self.scan(repeat=True)

    def stop_repeat(self):
        self.repeating = False
        if self.repeat_timer is not None:
            self.root.after_cancel(self.repeat_timer)
            self.repeat_timer = None
        self.update_sweep_buttons()

    def abort_sweep(self):
        if self.cancel is None: return
        self.cancel.set()
        self.sweep_future.cancel()  # May still be queued behind a temperature read.
        self.stop_repeat()
        self.status.set('Aborting sweep…')

    def update_sweep_buttons(self):
        self.abort_button.configure(state='normal' if self.cancel and not self.cancel.is_set() else 'disabled')
        state = 'disabled' if self.busy or self.repeating else 'normal'
        for widget in (self.run, self.cal_button): widget.configure(state=state)
        self.repeat_button.configure(text='Stop after sweep' if self.repeating else 'Continuous sweep',
                                     state='normal' if self.repeating else state)

    def reset_thermal(self, *_):
        self.show_connection('Checking')
        self.thermal_generation += 1
        self.thermal_history.samples.clear()
        self.thermal_due = 0
        self.thermal_text.set('Reading temperature...')

    def poll_thermal(self):
        now = monotonic()
        source = self.port.get()
        if self.thermal_future is not None and self.thermal_future.done():
            job, self.thermal_future = self.thermal_future, None
            if self.thermal_job_generation == self.thermal_generation:
                try:
                    stamp, value = job.result()
                    self.show_connection('Connected')
                    text = self.thermal_history.record(stamp,value)
                except OSError:
                    self.show_connection('Not responding')
                    self.thermal_history.samples.clear()
                    text = 'Temperature unavailable; retrying'
                self.thermal_text.set(f'{source}: {text}')
                self.thermal_due = now + 5
        if not self.busy and self.thermal_future is None and now >= self.thermal_due:
            def read():
                value = self.device.run(8, temperature_c, source)
                return monotonic(), value
            self.thermal_job_generation = self.thermal_generation
            self.thermal_future = self.pool.submit(read)
        samples = self.thermal_history.samples
        if samples and now-samples[-1][0] > 15:
            self.thermal_text.set(f'{source}: last {samples[-1][1]:.1f} °C | Stale; awaiting reading')
        self.thermal_timer = self.root.after(250,self.poll_thermal)

    def settings(self):
        start, stop = (round(float(field.get())*1e6) for field in (self.low,self.high))
        mode = self.mode.get()
        if self.grid_mode.get() == 'Max accuracy':
            spec = Sweep.densest(start, stop, mode)
        elif self.grid_mode.get() == 'Step size':
            hz = float(self.step.get())*1000
            if not hz.is_integer(): raise ValueError('Enter a step in kHz with 10 Hz resolution.')
            spec = Sweep.from_step(start, stop, int(hz), mode)
        else:
            spec = Sweep(start, stop, int(self.points.get()), mode)
        return self.port.get(), spec

    def update_cal_state(self):
        try:
            key = self.settings()
            spec = key[1]
            note = f'{spec.points} points | nominal spacing {(spec.stop-spec.start)/(spec.points-1)/1000:g} kHz'
            if self.grid_mode.get() == 'Max accuracy':
                for var,value in ((self.points,str(spec.points)),(self.step,f'{(spec.stop-spec.start)/(spec.points-1)/1000:.12g}')):
                    if var.get() != value: var.set(value)
                note += ' | 64 calibration sweeps per standard (slower)'
            loaded = key in self.calibrations
            text = 'OSL Calibration loaded' if loaded else 'No calibration for this sweep'
            color = '#76dfad' if loaded else '#ff9696'
        except (ValueError, OverflowError) as exc:
            note = str(exc)
            text = 'Invalid grid'
            color = theme.TEXT
        for label, choice in [('Points','Points'),('Step / kHz','Step size')]:
            self.fields[label].configure(state='normal' if self.grid_mode.get()==choice else 'disabled')
        self.grid_note.set(note)
        self.cal_state.set(text)
        self.cal_label.configure(foreground=color)

    def start_job(self, key, standard, done, failed=None, preview=None):
        cancel = Event()
        self.cancel = cancel if standard is None else None
        self.busy = True
        self.update_sweep_buttons()
        updates = SimpleQueue()
        total = key[1].points
        prefix = f'Sweeping {standard or "measurement"} on {key[0]}'
        self.status.set(f'{prefix}: waiting for first data (0 / {total} points)')
        samples = []
        future = self.sweep_future = self.pool.submit(
            self.device.run, sweep_timeout(total), acquire, *key,
            standard=standard, variant=self.sequence, on_samples=updates.put, cancel=cancel)
        def finish():
            previous = len(samples)
            try:
                while True:
                    samples.extend(updates.get_nowait())
            except Empty:
                pass
            if not future.done():
                if len(samples) != previous and not cancel.is_set():
                    self.status.set(f'{prefix}: {len(samples)} / {total} points')
                    if preview: preview(samples)
                self.root.after(50,finish); return
            had_preview = self.preview is not None
            self.preview = None
            self.cancel = None
            self.busy = False
            self.update_sweep_buttons()
            try:
                if future.cancelled(): raise SweepAborted()
                if cancel.is_set() and not isinstance(future.exception(), DeviceStalled):
                    raise SweepAborted()
                identity, values = future.result()
                if key[0] == self.port.get(): self.show_connection('Connected')
                self.status.set(f'{key[0]} | {identity} | {key[1].points} points')
                done(values)
            except SweepAborted:
                if had_preview: self.draw()
                self.status.set('Sweep aborted. No partial measurement saved.')
            except (OSError,ValueError) as exc:
                if had_preview: self.draw()
                self.stop_repeat()
                if isinstance(exc, OSError) and key[0] == self.port.get():
                    self.show_connection('Not responding')
                self.status.set(f'Acquisition failed: {exc}')
                if failed is not None: failed(exc)
        finish()

    def calibrate(self):
        try:
            key = self.settings()
            if key[1].mode != 'Reflection': raise ValueError('OSL requires Reflection mode.')
        except (ValueError,OverflowError) as exc:
            messagebox.showerror('Calibration',str(exc)); return
        return cal_dialog.Capture(self,key)

    def scan(self, repeat=False):
        try: key = self.settings()
        except (ValueError,OverflowError) as exc:
            messagebox.showerror('Invalid sweep',str(exc)); return
        name = self.name.get().strip() or 'Sweep'
        cal = self.calibrations.get(key)
        self.repeating = repeat
        label = f'{self.sequence + 1}: {name}'
        def next_pass():
            self.repeat_timer = None
            self.start_job(key,None,store,preview=show_partial)

        def show_partial(raw):
            values = cal.correct(raw, partial=True) if cal else raw
            self.preview = (label, (key, cal.id if cal else None, raw, values))
            self.draw()

        def store(raw):
            self.sequence += 1
            if label not in self.traces:
                self.listing.insert('end',label)
                self.listing.selection_clear(0,'end')
                self.listing.selection_set('end'); self.listing.see('end')
            self.traces[label] = (key, cal.id if cal else None, raw, cal.correct(raw) if cal else raw)
            self.draw()
            if self.repeating and not self.closing and self.settings_unchanged(key):
                self.repeat_timer = self.root.after(150,next_pass)
            else:
                self.stop_repeat()
        next_pass()

    def settings_unchanged(self, key):
        try: return self.settings() == key
        except (ValueError, OverflowError): return False

    def selected(self):
        sel = self.listing.curselection()
        return self.listing.get(sel[0]) if sel else None

    def set_reference(self):
        if self.selected(): self.reference = self.selected(); self.draw()

    def clear_reference(self):
        self.reference = None; self.draw()

    def remove(self):
        label = self.selected()
        if not label: return
        self.markers.remove_measurement(label)
        del self.traces[label]; self.listing.delete(self.listing.curselection()[0])
        if self.reference == label: self.reference = None
        if self.traces: self.listing.selection_set('end')
        self.draw()

    def series(self, live=False):
        active = self.traces.get(self.selected())
        ref = self.traces.get(self.reference)
        metric = self.metric.get()
        traces = self.traces
        if live and self.preview:
            label, active = self.preview
            traces = {**traces, label: active}
        if not active: return
        for label, trace in traces.items():
            if trace[:2] != active[:2]: continue
            if metric in ('VSWR','Smith chart') and not trace[1]: continue
            values = trace[3]
            if metric == 'Difference to reference':
                if not ref or ref[:2] != trace[:2]: continue
                values = [z/r if r else complex(math.nan,math.nan) for z,r in zip(values,ref[3])]
            y = [vswr(z) if metric=='VSWR' else db(z) for z in values]
            phase = [math.degrees(cmath.phase(z)) if z else math.nan for z in values]
            if metric == 'Smith chart':
                y, phase = [z.real for z in values], [z.imag for z in values]
            yield label,trace,y,phase

    def place_marker(self, event):
        if event.button != 1 or event.dblclick or event.inaxes is None: return
        if self.marker_data is None: return
        x, y, phase = self.marker_data
        if event.inaxes is self.smith_ax:
            points = self.smith_ax.transData.transform(list(zip(y, phase)))
            valid = [i for i, (a,b) in enumerate(points) if math.isfinite(a) and math.isfinite(b)]
            if not valid: return
            i = min(valid, key=lambda i: (points[i][0]-event.x)**2 + (points[i][1]-event.y)**2)
            self.markers.add(x[i], self.selected())
        elif event.inaxes in (self.mag, self.phase) and x[0] <= event.xdata <= x[-1]:
            self.markers.add(round(event.xdata, 6), self.selected())

    def draw(self):
        for ax in (self.mag,self.phase):
            ax.clear()
            for axis in (ax.xaxis, ax.yaxis):
                axis.set_minor_locator(AutoMinorLocator(5))
            ax.xaxis.set_major_locator(FrequencyLocator())
            ax.grid(which='major', alpha=.32)
            ax.grid(which='minor', alpha=.14, linewidth=.5)
            ax.spines[['right','top']].set_visible(False)
        metric = self.metric.get()
        active = self.traces.get(self.selected())
        selected = active
        if self.preview: active = self.preview[1]
        is_smith = metric == 'Smith chart'
        self.smith_ax.set_visible(is_smith)
        visible = [self.show_mag.get(),self.show_phase.get()]
        for i,ax in enumerate((self.mag,self.phase)):
            ax.set_visible(visible[i] and not is_smith)
            ax.set_subplotspec(self.dual_layout[i] if all(visible) else self.smith_ax.get_subplotspec())
        self.mag.tick_params(labelbottom=not visible[1])
        self.mag.set_xlabel('Frequency (MHz)' if not visible[1] else '')
        reference = self.traces.get(self.reference)
        for label in self.check_labels.values():
            label.pack_forget()
        for rule in self.rules:
            result = rule.evaluate(selected, reference)
            label = self.check_labels[rule.mode]
            label.configure(text=f'{rule.mode}: {result}', foreground=check_dialog.result_color(result))
            label.pack(anchor='w')
        if is_smith: smith.grid(self.smith_ax)
        self.ylabel = {'Smith chart':'S11_real','VSWR':'VSWR (50 ohm)','Difference to reference':'Magnitude difference (dB)','Magnitude':'S11 (dB)' if active and active[1] else 'Raw detector (dB re 1 count)'}[metric]
        self.mag.set_ylabel(self.ylabel); self.phase.set_xlabel('Frequency (MHz)')
        self.phase.set_ylabel('Relative phase (deg)' if metric=='Difference to reference' else 'Phase (deg)')
        self.marker_data = None
        entries = []
        count = 0
        for label,trace,y,phase in self.series(live=True):
            x = [v/1e6 for v in trace[0][1].frequencies()[:len(y)]]; ref = label==self.reference
            partial = self.preview and label == self.preview[0]
            if not partial and label == self.selected(): self.marker_data = x, y, phase
            if is_smith:
                line, = self.smith_ax.plot(y,phase,'--' if ref else '-', label=label+(' [ref]' if ref else ''))
            else:
                line, = self.mag.plot(x,y,'--' if ref else '-',label=label+(' [ref]' if ref else ''))
                self.phase.plot(x,phase,'--' if ref else '-',color=line.get_color(),label=line.get_label())
            if partial:
                count += 1
                continue
            entries.extend(self.markers.plot((self.mag,self.phase), self.smith_ax, x,y,phase,
                                             trace=trace, name=label, color=line.get_color()))
            count += 1
        if count and visible[0] and self.show_check_limits.get():
            check_dialog.plot_limits(self.mag, self.rules, metric, active, reference)
        if is_smith and not count:
            if not active:
                hint = 'Select a calibrated reflection measurement.'
            else:
                (port, spec), *_ = active
                hint = (f'{port} | {spec.start/1e6:g}-{spec.stop/1e6:g} MHz | {spec.points} points\n'
                        'Capture or load OSL on this exact reflection grid, then run a new sweep.')
            self.smith_ax.text(.5,.5,hint,transform=self.smith_ax.transAxes,ha='center',va='center',
                               bbox=dict(facecolor='#16212d',edgecolor='#506578',pad=8))
        if count: (self.smith_ax if is_smith else self.mag if visible[0] else self.phase).legend(loc='upper left', fontsize='small')
        if entries and (is_smith or any(visible)):
            self.markers.legend(self.smith_ax if is_smith else self.mag if visible[0] else self.phase, entries)
        title = 'Run a sweep to start' if not active else f'{active[0][0]} / {active[0][1].mode} / ' + ('OSL corrected' if active[1] else 'Raw detector')
        self.mag.set_title(title,loc='left')
        note = f'{count}/{len(self.traces)} plotted (same source, grid and calibration).\nReference: {self.reference or "none"}'
        if self.preview: note = f'Live sweep: {len(active[3])}/{active[0][1].points} points.'
        if active and not count: note += '\nSelect a compatible reference.' if metric.startswith('Difference') else f'\n{metric} requires calibrated reflection.'
        if active and active[1]:
            valid = [(abs(z),f) for f,z in zip(active[0][1].frequencies(),active[3]) if math.isfinite(abs(z))]
            if valid:
                r,f = min(valid); note += f'\nSelected: best S11 {db(r):.1f} dB at {f/1e6:.2f} MHz.'
        self.axes_button.configure(state='disabled' if is_smith else 'normal')
        if not is_smith:
            if 'Frequency (MHz)' in self.axis_limits: self.mag.set_xlim(self.axis_limits['Frequency (MHz)'])
            elif active:
                spec = active[0][1]
                self.mag.set_xlim(spec.start/1e6, spec.stop/1e6)
            for ax in (self.mag,self.phase):
                if ax.get_ylabel() in self.axis_limits: ax.set_ylim(self.axis_limits[ax.get_ylabel()])
        if active and metric=='Magnitude' and not active[1] and active[0][1].mode=='Reflection':
            note += '\nRaw counts, not S11. Activate OSL and run a new sweep.'
        self.info.set(note); self.canvas.draw_idle()

    def export(self):
        rows = list(self.series())
        if not rows: return
        path = filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('CSV','*.csv')])
        if not path: return
        try:
            with open(path,'w',newline='',encoding='utf-8') as out:
                w = csv.writer(out)
                w.writerow(['measurement','reference','source','mode','calibration','frequency_hz','raw_i','raw_q',self.ylabel,'S11_imag' if self.metric.get()=='Smith chart' else self.phase.get_ylabel()])
                for label,(key,cal,raw,_),y,phase in rows:
                    w.writerows((label,self.reference or '',key[0],key[1].mode,cal or 'raw',f,z.real,z.imag,a,b) for f,z,a,b in zip(key[1].frequencies(),raw,y,phase))
        except OSError as exc: messagebox.showerror('Export failed',str(exc))

    def close(self):
        self.closing = True
        self.stop_repeat()
        if self.busy:
            self.status.set('Waiting for current acquisition to release the port before closing.')
            self.root.after(200,self.close); return
        self.root.after_cancel(self.thermal_timer)
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()


def main():
    root = tk.Tk()
    Bench(root)
    root.mainloop()


if __name__ == '__main__':
    main()
