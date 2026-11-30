"""TinyBench desktop workstation."""
import cmath
import csv
import math
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from tkinter import filedialog, messagebox, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
from serial.tools.list_ports import comports

from .device import Sweep, acquire


class Bench:
    def __init__(self, root):
        self.root = root
        root.title('TinyBench  /  miniVNA tiny')
        root.geometry('1050x690')
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.trace = self.reference = None
        self.busy = False
        root.protocol('WM_DELETE_WINDOW', self.close)
        head = tk.Frame(root, bg='#14283b', padx=20, pady=14)
        head.pack(fill='x')
        tk.Label(head, text='TinyBench', font=('Segoe UI', 22, 'bold'), fg='white', bg='#14283b').pack(side='left')
        tk.Label(head, text='miniVNA tiny   /   Sweep workstation', fg='#a6ddd8', bg='#14283b', padx=18).pack(side='left')
        bar = ttk.Frame(root, padding=12)
        bar.pack(fill='x')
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
            return var
        self.port = field('Source', 'COM32', sorted({'COM32', *(p.device for p in comports())})+['Simulator'])
        self.mode = field('Measurement', 'Reflection', ['Reflection', 'Transmission'])
        self.low = field('Start / MHz', '10')
        self.high = field('Stop / MHz', '100')
        self.points = field('Points', '201')
        self.run = ttk.Button(bar, text='Run sweep', command=self.scan)
        self.run.pack(side='left', padx=10)
        self.fig = Figure(layout='constrained', facecolor='#f6f8fa')
        self.mag, self.phase = self.fig.subplots(2, sharex=True)
        self.canvas = FigureCanvasTkAgg(self.fig, root)
        footer = ttk.Frame(root, padding=8)
        footer.pack(side='bottom', fill='x')
        self.status = tk.StringVar(value='Ready. Choose Run sweep, or select Simulator to work offline.')
        ttk.Label(footer, textvariable=self.status).pack(side='left')
        actions = ttk.Frame(root)
        actions.pack(side='bottom', fill='x')
        NavigationToolbar2Tk(self.canvas, actions, pack_toolbar=False).pack(side='left')
        self.buttons = []
        for name, callback in [('Export CSV', self.export), ('Clear reference', self.clear), ('Use as reference', self.capture)]:
            btn = ttk.Button(actions, text=name, command=callback, state='disabled')
            btn.pack(side='right', padx=3)
            self.buttons.append(btn)
        self.canvas.get_tk_widget().pack(fill='both', expand=True)
        self.draw()

    def scan(self):
        try:
            spec = Sweep(round(float(self.low.get())*1e6), round(float(self.high.get())*1e6), int(self.points.get()), self.mode.get())
        except (ValueError, OverflowError) as exc:
            messagebox.showerror('Invalid sweep', str(exc)); return
        source = self.port.get()
        self.busy = True
        self.run.configure(state='disabled')
        self.status.set(f'Acquiring {spec.points} points from {source} ...')
        future = self.pool.submit(acquire, source, spec)
        def finish():
            if not future.done():
                self.root.after(50, finish); return
            self.busy = False
            self.run.configure(state='normal')
            try:
                identity, values = future.result()
            except Exception as exc:
                self.status.set(f'Sweep failed: {exc}'); return
            self.trace = (source, spec, values)
            self.status.set(f'{source}  |  {identity}  |  {spec.points} points acquired')
            self.draw()
        finish()

    def capture(self):
        self.reference = self.trace
        self.draw()

    def clear(self):
        self.reference = None
        self.draw()

    def rows(self):
        source, spec, values = self.trace
        relative = self.reference is not None and self.reference[:2] == (source,spec)
        for i, (f,z) in enumerate(zip(spec.frequencies(), values)):
            v = z
            if relative:
                ref = self.reference[2][i]
                v = z/ref if ref else complex(math.nan,math.nan)
            mag = 20*math.log10(abs(v)) if abs(v)>0 else math.nan
            yield f, z.real, z.imag, mag, math.degrees(cmath.phase(v)) if v else math.nan

    def draw(self):
        for ax in (self.mag, self.phase):
            ax.clear(); ax.grid(alpha=.22); ax.spines[['right','top']].set_visible(False)
        self.phase.set_xlabel('Frequency (MHz)')
        self.phase.set_ylabel('Phase (degrees)')
        relative = self.trace and self.reference and self.trace[:2] == self.reference[:2]
        self.mag.set_ylabel('Relative magnitude (dB)' if relative else 'Magnitude (dB re 1 count)')
        title = 'No sweep yet'
        if self.trace:
            f, _, _, m, p = zip(*self.rows())
            for ax, y, color in [(self.mag,m,'#007d76'),(self.phase,p,'#466bb0')]:
                ax.plot([v/1e6 for v in f], y, color=color, linewidth=1.6)
            title = f'{self.trace[0]}  /  {self.trace[1].mode}  /  ' + ('Reference normalized' if relative else 'Raw detector response')
            if self.reference and not relative:
                title += ' (reference grid or source differs)'
            for i,btn in enumerate(self.buttons):
                btn.configure(state='disabled' if i==1 and not self.reference else 'normal')
        self.mag.set_title(title, loc='left')
        self.canvas.draw_idle()

    def export(self):
        path = filedialog.asksaveasfilename(defaultextension='.csv', filetypes=[('CSV','*.csv')])
        if path:
            try:
                with open(path,'w',newline='',encoding='utf-8') as out:
                    writer = csv.writer(out)
                    relative = self.reference and self.reference[:2] == self.trace[:2]
                    writer.writerow(['source','mode','frequency_hz','raw_i','raw_q','relative_db' if relative else 'db_re_1_count','relative_phase_deg' if relative else 'raw_phase_deg'])
                    writer.writerows((self.trace[0],self.trace[1].mode,*row) for row in self.rows())
            except OSError as exc:
                messagebox.showerror('Export failed',str(exc))

    def close(self):
        if self.busy:
            self.status.set('Waiting for current acquisition to release the port before closing.')
            self.root.after(200,self.close); return
        self.pool.shutdown(wait=False)
        self.root.destroy()


def main():
    root = tk.Tk()
    Bench(root)
    root.mainloop()


if __name__ == '__main__':
    main()
