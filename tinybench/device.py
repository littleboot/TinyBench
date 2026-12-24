"""miniVNA Tiny sweep protocol, using the default 10 Hz synthesizer units."""
from time import monotonic
from dataclasses import dataclass
from math import cos, sin, pi

from concurrent.futures import Future
from threading import Thread

import serial


@dataclass(frozen=True)
class Sweep:
    start: int
    stop: int
    points: int
    mode: str

    def __post_init__(self):
        if self.mode not in ('Reflection', 'Transmission'):
            raise ValueError('Select a measurement mode.')
        if not 1_000_000 <= self.start < self.stop <= 3_000_000_000:
            raise ValueError('Enter an increasing range between 1 and 3000 MHz.')
        if not 2 <= self.points <= 2001:
            raise ValueError('Choose between 2 and 2001 points.')
        if self.start % 10 or self.stop % 10 or self.stop-self.start < 10*(self.points-1):
            raise ValueError('Use 10 Hz endpoint resolution and at least 10 Hz per step.')

    @classmethod
    def from_step(cls, start, stop, step_hz, mode):
        if step_hz < 10 or step_hz % 10:
            raise ValueError('Step must be a positive multiple of 10 Hz.')
        intervals, remainder = divmod(stop-start, step_hz)
        if remainder:
            raise ValueError('Step must divide the span exactly. Adjust step or endpoints.')
        return cls(start, stop, intervals+1, mode)

    @classmethod
    def densest(cls, start, stop, mode):
        return cls(start, stop, min(2001, (stop-start)//10+1), mode)

    def frequencies(self):
        step = (self.stop-self.start)//(self.points-1)
        return [self.start+i*step for i in range(self.points)]

    def command(self):
        mode = 7 if self.mode == 'Reflection' else 6
        return f'{mode}\r{self.start//10}\r{self.stop//10}\r{self.points}\r\r'.encode('ascii')


def decode(payload: bytes, points: int) -> list[complex]:
    if len(payload) != points*12:
        raise IOError(f'Incomplete sweep: received {len(payload)} of {points*12} bytes.')
    words = [int.from_bytes(payload[i:i+3], 'little') for i in range(0,len(payload),3)]
    return [complex(a-c,b-d)/2 for a,b,c,d in zip(*[iter(words)]*4)]


class DeviceStalled(TimeoutError):
    pass


class DeviceGuard:
    """Called serially by the single I/O executor. Never overlap port owners."""
    def __init__(self):
        self.pending = None

    def run(self, timeout, operation, *args, **kwargs):
        # Windows CloseHandle can hang even after all serial reads completed.
        # Keep that call off the executor thread, which Python joins on exit.
        if self.pending is not None and not self.pending.done():
            raise DeviceStalled('Serial port still blocked. Reconnect the VNA and retry.')
        result = self.pending = Future()

        def invoke():
            try:
                result.set_result(operation(*args, **kwargs))
            except BaseException as exc:
                result.set_exception(exc)

        Thread(target=invoke, daemon=True, name='VNA serial I/O').start()
        try:
            return result.result(timeout=timeout)
        except TimeoutError:
            if result.done():
                return result.result()
            if kwargs.get('cancel') is not None:
                kwargs['cancel'].set()
            raise DeviceStalled('Serial port timed out. Reconnect the VNA and retry.') from None


def sweep_read_timeout(points):
    return 4 + points * 0.02


def sweep_timeout(points):
    # Include identification, writes and closing in addition to the read budget.
    return sweep_read_timeout(points) + 10


class SweepAborted(Exception):
    pass


def acquire(port: str, sweep: Sweep, *, standard=None, variant=0, on_samples=None, cancel=None) -> tuple[str, list[complex]]:
    def check_abort():
        if cancel is not None and cancel.is_set(): raise SweepAborted()
    check_abort()
    if port == 'Simulator':
        data = []
        for f in sweep.frequencies():
            check_abort()
            x = 2*pi*f/100_000_000
            response = complex(cos(x),sin(x))
            if sweep.mode == 'Reflection':
                delta = (f-(2.44e9+(variant%5)*5e6))/40e6
                gamma = {'Open': 1, 'Short': -1, 'Load': 0}.get(standard, (0.09+0.8j*delta)/(1+1j*delta))
                data.append(1500j + 80000*response*gamma/(1-0.1j*gamma))
            else:
                data.append(80000*(1+0.4*response))
            if on_samples and (len(data) % 32 == 0 or len(data) == sweep.points):
                on_samples(data[((len(data)-1)//32)*32:])
        return 'Simulator', data
    with serial.Serial(port, 921600, timeout=1.5, write_timeout=2) as device:
        device.reset_input_buffer()
        device.write(b'9\r')
        identity = device.read_until(b'\n', 128).decode('ascii', 'replace').strip()
        if 'tiny' not in identity.lower():
            raise IOError('No miniVNA Tiny firmware response. Check port and close vna/J.')
        check_abort()
        device.timeout = .1
        device.write(sweep.command())
        deadline = monotonic() + sweep_read_timeout(sweep.points)
        payload = bytearray()
        decoded = 0
        total = 12*sweep.points
        while len(payload) < total:
            check_abort()
            remaining = deadline - monotonic()
            if remaining <= 0:
                break
            chunk = device.read(min(12*32, total-len(payload)))
            if not chunk:
                continue
            payload.extend(chunk)
            complete = len(payload)//12
            if on_samples and complete > decoded:
                on_samples(decode(payload[12*decoded:12*complete], complete-decoded))
                decoded = complete
        check_abort()
        if not payload:
            raise IOError(f'{port}: {identity} identified, but no sweep data returned ({sweep.points} points). Try a smaller sweep; if it also fails, reconnect the VNA.')
        return identity, decode(payload, sweep.points)



def temperature_c(port):
    """Instrument temperature, in tenths of a degree on the wire."""
    if port == 'Simulator':
        return 25.0
    with serial.Serial(port, 921600, timeout=1.5, write_timeout=2) as device:
        device.reset_input_buffer()
        device.write(b'9\r')
        if b'tiny' not in device.read_until(b'\n',128).lower():
            raise IOError('Tiny did not identify itself.')
        device.write(b'10\r')
        raw = device.read(2)
        if len(raw) != 2:
            raise IOError('Temperature reading timed out.')
        return int.from_bytes(raw,'little')/10
