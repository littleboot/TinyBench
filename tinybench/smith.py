"""Normalized 50-ohm impedance Smith grid in the complex reflection plane."""
from matplotlib.patches import Circle
import numpy as np


def grid(ax):
    ax.clear(); ax.set_aspect('equal'); ax.set_axis_off()
    ax.set(xlim=(-1.12,1.12),ylim=(-1.12,1.12),title='Impedance Smith chart / 50 ohm')
    ax.add_patch(Circle((0,0),1,fill=False,color='#52687a'))
    ax.plot([-1,1],[0,0],color='#9aa9b4',lw=.8)
    for v in (.2,.5,1,2,5):
        ax.add_patch(Circle((v/(1+v),0),1/(1+v),fill=False,color='#475e70',lw=.7))
        ax.text((v-1)/(v+1),.015,f'{v:g}',fontsize=7,color='#bacbd7')
        for x in (v,-v):
            z = np.r_[0,np.geomspace(.001,500,180)] + 1j*x
            g = (z-1)/(z+1)
            ax.plot(g.real,g.imag,color='#475e70',lw=.7)
            ax.text(g[0].real*1.065,g[0].imag*1.065,f'{x:+g}j',ha='center',va='center',fontsize=7)
