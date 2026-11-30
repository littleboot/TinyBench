import unittest
from tinybench.device import Sweep, acquire, decode


class ProtocolTests(unittest.TestCase):
    def test_wire_command(self):
        spec = Sweep(10_000_000, 11_000_000, 51, 'Reflection')
        self.assertEqual(spec.command(), b'7\r1000000\r1100000\r51\r\r')
        self.assertEqual(spec.frequencies()[-1], spec.stop)

    def test_unsigned_24_bit_differencing(self):
        payload = b''.join(x.to_bytes(3, 'little') for x in (0xffffff,1,1,4))
        self.assertEqual(decode(payload, 1), [complex(8388607,-1.5)])

    def test_truncated_frame(self):
        with self.assertRaises(IOError):
            decode(bytes(11), 1)

    def test_invalid_span(self):
        with self.assertRaises(ValueError):
            Sweep(1_000_000,1_000_010,3,'Transmission')

    def test_simulator(self):
        spec = Sweep(1_000_000,2_000_000,11,'Transmission')
        self.assertEqual(len(acquire('Simulator', spec)[1]),11)
