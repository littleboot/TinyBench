"""Frequency markers shared across measurement views."""
import math
from bisect import bisect_left
from cmath import phase as angle
from matplotlib.legend import Legend
from matplotlib.lines import Line2D
from .calibration import db
from tkinter import simpledialog, ttk


class Markers:
    def __init__(self, parent, redraw):
        self.redraw = redraw
        self.values = {}
        ttk.Label(parent, text='Markers · click plot to place').pack(anchor='w', pady=(6, 0))
        box = ttk.Frame(parent); box.pack(fill='x')
        self.list = ttk.Treeview(box, columns=('MHz', 'state'), height=3, selectmode='browse')
        for col, title, width in [('#0', 'ID', 38), ('MHz', 'MHz', 85), ('state', 'Status', 52)]:
            self.list.heading(col, text=title)
            self.list.column(col, width=width, minwidth=30)
        scroll = ttk.Scrollbar(box, command=self.list.yview)
        self.list.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y'); self.list.pack(fill='x', expand=True)
        self.list.bind('<Double-1>', self.double_click)
        self.list.bind('<Return>', lambda _: self.edit(self.selected()))
        row = ttk.Frame(parent); row.pack(fill='x')
        for title, action in [('Show / hide', self.toggle), ('Remove', self.remove)]:
            ttk.Button(row, text=title, command=action).pack(side='left', fill='x', expand=True)

    def selected(self):
        selection = self.list.selection()
        return selection[0] if selection else None

    def update(self, key, owner, mhz, visible):
        self.values[key] = owner, mhz, visible
        self.list.item(key, values=(f'{mhz:.6f}'.rstrip('0').rstrip('.'), 'Shown' if visible else 'Hidden'))
        self.redraw()

    def add(self, mhz, owner):
        number = 1
        while f'M{number}' in self.values: number += 1
        key = f'M{number}'
        self.list.insert('', 'end', iid=key, text=key)
        self.list.selection_set(key); self.list.see(key)
        self.update(key, owner, mhz, True)

    def double_click(self, event):
        self.edit(self.list.identify_row(event.y))
        return 'break'

    def edit(self, key):
        if not key: return
        owner, mhz, visible = self.values[key]
        new = simpledialog.askfloat(f'Edit {key}', 'Frequency (MHz):', initialvalue=mhz,
                                    minvalue=1, maxvalue=3000, parent=self.list)
        if new is not None and math.isfinite(new): self.update(key, owner, new, visible)

    def toggle(self):
        key = self.selected()
        if key:
            owner, mhz, visible = self.values[key]
            self.update(key, owner, mhz, not visible)

    def remove(self):
        key = self.selected()
        if key:
            neighbor = self.list.prev(key) or self.list.next(key)
            del self.values[key]
            self.list.delete(key)
            if neighbor:
                self.list.selection_set(neighbor)
                self.list.focus(neighbor)
                self.list.see(neighbor)
            self.redraw()

    def remove_measurement(self, name):
        for key, (owner, _, _) in list(self.values.items()):
            if owner == name:
                self.list.delete(key)
                del self.values[key]

    def plot(self, axes, smith, x, y, phase, *, trace, name, color):
        labels = []
        calibrated = trace[0][1].mode == 'Reflection' and bool(trace[1])
        for key, (owner, mhz, visible) in self.values.items():
            if owner != name or not visible or not x[0] <= mhz <= x[-1]: continue
            right = bisect_left(x, mhz)
            i = right-1 if right and mhz-x[right-1] <= x[right]-mhz else right
            z = trace[3][i]
            magnitude = f'{db(z):.2f} dB' if calibrated else f'{abs(z):.2f} counts'
            degrees = f'{math.degrees(angle(z)):.1f}°' if z else '—'
            labels.append(f'{key}  {x[i]:.6f}'.rstrip('0').rstrip('.') + f' MHz: {magnitude}, {degrees}')
            if smith.get_visible():
                smith.plot(y[i], phase[i], 'v', color=color)
                smith.annotate(key, (y[i], phase[i]), xytext=(4, 4), textcoords='offset points', color=color)
            else:
                for ax in axes:
                    if ax.get_visible():
                        ax.axvline(mhz, color=color, lw=1, ls=':')
                        ax.annotate(key, (mhz, .9), xycoords=ax.get_xaxis_transform(),
                                    xytext=(3, 0), textcoords='offset points', color=color)
        if labels:
            quantity = 'S11' if calibrated else 'Raw detector'
            return [(f'{name} · {quantity}', color, True), *((label, color, False) for label in labels)]
        return []

    @staticmethod
    def legend(host, entries):
        handles = [Line2D([], [], color=color, marker='' if heading else 'v',
                          ls='-' if heading else '') for _, color, heading in entries]
        legend = Legend(host, handles, [label for label, _, _ in entries], loc='upper right',
                        framealpha=.96, fontsize='small', handlelength=1)
        for text, (_, color, heading) in zip(legend.get_texts(), entries):
            if heading: text.set_color(color)
        host.add_artist(legend)
