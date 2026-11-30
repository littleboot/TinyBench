"""Band-limited acceptance checks. Band edges use linear magnitude interpolation."""
from dataclasses import dataclass
import math
import numpy as np

PRESETS = {'Wi-Fi 2.4 GHz': (2400,2483.5), 'Wi-Fi 5 GHz (lower; unsupported)': (5150,5250),
           '915 MHz antenna': (902,928), 'Custom': (2000,3000)}
MODES = ('Reflection ceiling', 'Matched bandwidth', 'Transmission loss')


@dataclass(frozen=True)
class Rule:
    mode: str
    low: float
    high: float
    limit: float
    width: float

    def __post_init__(self):
        if self.mode not in MODES or not all(map(math.isfinite,(self.low,self.high,self.limit,self.width))):
            raise ValueError('Enter finite numeric limits.')
        if not 0 < self.low < self.high or self.limit < 0 or self.width < 0:
            raise ValueError('Use an increasing band and nonnegative limits.')
        if self.mode == MODES[1] and not 0 < self.width <= self.high-self.low:
            raise ValueError('Required bandwidth must fit inside the check band.')

    def evaluate(self, trace, ref):
        if self.low < 1 or self.high > 3000: return 'Unsupported: Tiny range is 1-3000 MHz.'
        if not trace: return 'Waiting for a measurement.'
        (source,spec),cal,_,values = trace
        loss = self.mode == MODES[2]
        if loss:
            if spec.mode != 'Transmission' or not ref or ref[:2]!=trace[:2] or ref is trace:
                return 'Needs a transmission DUT and separate matching through reference.'
            values = [z/r if r else complex(math.nan) for z,r in zip(values,ref[3])]
        elif spec.mode != 'Reflection' or not cal:
            return 'Needs an OSL-calibrated reflection measurement.'
        x = np.asarray(spec.frequencies()) / 1e6
        if x[0]>self.low or x[-1]<self.high: return 'Incomplete: sweep does not cover the check band.'
        grid = np.r_[self.low,x[(x>self.low)&(x<self.high)],self.high]
        v = np.interp(grid,x,np.abs(values))
        if not np.isfinite(v).all(): return 'Incomplete: invalid data in band.'
        threshold = 10**(-self.limit/20)
        if self.mode == MODES[1]:
            longest = run = 0.
            for a,b,delta in zip(v,v[1:],np.diff(grid)):
                if a<=threshold and b<=threshold: run += delta
                elif a<=threshold: run += delta*(threshold-a)/(b-a)
                elif b<=threshold: run = delta*(threshold-b)/(a-b)
                else: run = 0.
                longest = max(longest,run)
                if b>threshold: run = 0.
            ok = longest+1e-9 >= self.width
            detail = f'{longest:.3f} MHz contiguous matched bandwidth (need {self.width:g} MHz)'
        else:
            worst = min(v) if loss else max(v)
            db = 20*math.log10(worst) if worst else -math.inf
            ok = worst>=threshold if loss else worst<=threshold
            detail = f'worst insertion loss {-db:.2f} dB (max {self.limit:g})' if loss else f'worst S11 {db:.2f} dB (max {-self.limit:g})'
        return ('PASS: ' if ok else 'FAIL: ') + detail
