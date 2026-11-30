"""One-minute device temperature history. Times are monotonic seconds."""
from collections import deque


class ThermalHistory:
    def __init__(self):
        self.samples = deque()

    def record(self, now, value):
        q = self.samples
        if q and now - q[-1][0] > 15:
            q.clear()  # A long acquisition or unplug must not imply stability.
        q.append((now, value))
        cutoff = now - 60
        while len(q) >= 2 and q[1][0] <= cutoff:
            q.popleft()
        prefix = f'{value:.1f} °C'
        if q[0][0] > cutoff:
            return f'{prefix} | Collecting history ({int(now-q[0][0])}/60 s)'
        t0,v0 = q[0]
        t1,v1 = q[1]
        baseline = v0 + (v1-v0)*(cutoff-t0)/(t1-t0)
        temps = [baseline, *(v for _,v in list(q)[1:])]
        span = round(max(temps)-min(temps),3)
        state = 'Stable' if span <= 0.3 else 'Changing'
        return f'{prefix} | {state} | Δ60s {value-baseline:+.1f} °C | range {span:.1f} °C'
