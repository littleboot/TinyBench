"""Shared dark palette for classic Tk, ttk, and embedded Matplotlib widgets."""
from tkinter import ttk

from matplotlib import rcParams
from cycler import cycler

BG = '#16212d'
FIELD = '#101923'
BUTTON = '#293c4e'
TEXT = '#e5edf5'
SELECT = '#285971'
GRID = '#506578'


def apply(root):
    root.configure(background=BG)
    for key, value in {'background': BG, 'foreground': TEXT, 'activeBackground': BUTTON,
                       'activeForeground': TEXT, 'selectBackground': SELECT,
                       'selectForeground': TEXT, 'selectColor': BUTTON,
                       'insertBackground': TEXT, 'Listbox.background': FIELD}.items():
        root.option_add('*' + key, value)
    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure('.', background=BG, foreground=TEXT, fieldbackground=FIELD,
                    troughcolor=FIELD, bordercolor=GRID, lightcolor=BUTTON,
                    darkcolor=BUTTON, arrowcolor=TEXT, insertcolor=TEXT,
                    selectbackground=SELECT, selectforeground=TEXT)
    style.configure('Treeview', background=FIELD, fieldbackground=FIELD, foreground=TEXT)
    style.map('Treeview', background=[('selected', '#79c9ff'), ('!selected', FIELD)],
              foreground=[('selected', FIELD), ('!selected', TEXT)])
    style.configure('Settings.TMenubutton', font=('Segoe UI Symbol', 16), background=BUTTON)
    style.configure('TButton', background=BUTTON)
    style.map('TButton', background=[('pressed', SELECT), ('active', '#36516a')],
              foreground=[('disabled', '#95a3af')])
    style.map('TCombobox', fieldbackground=[('readonly', FIELD)],
              foreground=[('readonly', TEXT)], background=[('active', BUTTON)])
    rcParams.update({'figure.facecolor': BG, 'axes.facecolor': FIELD,
                     'axes.edgecolor': GRID, 'text.color': TEXT, 'axes.labelcolor': TEXT,
                     'xtick.color': TEXT, 'ytick.color': TEXT, 'grid.color': '#93a8b8',
                     'legend.facecolor': BG, 'legend.edgecolor': GRID,
                     'axes.prop_cycle': cycler(color=['#57d6cb','#ffb76b','#91baff',
                                                     '#f698c8','#cfb6ff','#c6dc7d'])})
