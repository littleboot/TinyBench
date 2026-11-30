"""Streaming vector average; each frequency bin is accumulated independently."""
from math import sqrt


class SweepAverage:
    def __init__(self, points):
        self.mean = [0j] * points
        self.count = 0
        self.scatter = 0.0

    def add(self, values):
        if len(values) != len(self.mean):
            raise ValueError('Sweep length changed during calibration.')
        self.count += 1
        for i, value in enumerate(values):
            delta = value - self.mean[i]
            self.mean[i] += delta / self.count
            self.scatter += abs(delta)**2 * ((self.count-1)/self.count)

    @property
    def rms_counts(self):
        if self.count < 2:
            return None
        return sqrt(self.scatter / ((self.count-1)*len(self.mean)))
