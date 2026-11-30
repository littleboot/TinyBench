"""Versioned per-user calibration library; files contain data, never executable objects."""
from dataclasses import asdict
from datetime import datetime
import json
from math import isfinite
import os
from pathlib import Path
from uuid import UUID

from .device import Sweep
from .calibration import Calibration


def library_path():
    return Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'TinyBench' / 'calibrations'


def save(folder, key, cal, temperature, origin, *, capture_stats=None):
    if not isfinite(temperature):
        raise ValueError('A finite temperature in Celsius is required.')
    stamp = datetime.now().astimezone()
    name = f'OSL_{stamp:%Y-%m-%d_%H-%M-%S%z}_{temperature:.1f}C_{cal.id[:8]}.json'
    data = dict(version=1, created=stamp.isoformat(), source=key[0], sweep=asdict(key[1]),
                temperature_c=temperature, temperature_source=origin, id=cal.id,
                terms=[[[z.real,z.imag] for z in row] for row in cal.terms])
    if capture_stats is not None:
        data['capture_stats'] = capture_stats
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / name
    temp = target.with_suffix('.tmp')
    try:
        temp.write_text(json.dumps(data,allow_nan=False),encoding='utf-8')
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)
    return target


def load(path):
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        spec = Sweep(**data['sweep'])
        terms = tuple(tuple(complex(*pair) for pair in row) for row in data['terms'])
        if (data['version'] != 1 or spec.mode != 'Reflection' or len(terms)!=spec.points
                or not isinstance(data['source'],str) or not isfinite(data['temperature_c'])
                or any(len(row)!=3 or not all(isfinite(abs(z)) for z in row) for row in terms)):
            raise ValueError('Invalid profile metadata or coefficients')
        return (data['source'],spec), Calibration(terms, UUID(data['id']).hex)
    except (ValueError,TypeError,KeyError,AttributeError,OverflowError) as exc:
        raise ValueError(f'Invalid calibration file: {path.name}') from exc
