"""One-port error correction and antenna comparison quantities."""
from dataclasses import dataclass
from math import inf, log10, nan
from uuid import uuid4


@dataclass(frozen=True)
class Calibration:
    terms: tuple
    id: str

    @classmethod
    def solve(cls, opened, shorted, loaded):
        terms = []
        for i, (o, s, l) in enumerate(zip(opened, shorted, loaded, strict=True)):
            a, b = o-l, s-l
            if min(abs(a), abs(b), abs(a-b)) <= max(1, abs(a), abs(b))*1e-5:
                raise ValueError(f'Standards indistinguishable at point {i+1}; check connections and repeat.')
            match = (a+b)/(a-b)
            terms.append((l, a*(1-match), match))
        return cls(tuple(terms), uuid4().hex)

    def correct(self, raw, *, partial=False):
        values = []
        for m, (offset, gain, match) in zip(raw, self.terms[:len(raw)] if partial else self.terms, strict=True):
            d = m-offset
            den = gain+match*d
            values.append(d/den if den else complex(nan, nan))
        return values


def db(z):
    return 20*log10(abs(z)) if z else -inf


def vswr(z):
    r = abs(z)
    return (1+r)/(1-r) if r < 1 else inf if r == 1 else nan
