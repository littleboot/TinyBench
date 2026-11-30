# TinyBench

A Python desktop sweep viewer for the miniVNA tiny. Double-click `TinyBench.cmd` in this prepared workspace. Close vna/J first so COM32 is free. No instrument command is sent until you click **Run sweep**. The serial port is released after each sweep.

## Fresh installation (Windows PowerShell)

Tested with Python 3.14 on Windows, with Tk installed.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m tinybench
```

## Measuring

Choose COM32 (or Simulator), measurement mode, endpoints in MHz, and point count. Use the plot toolbar to zoom, pan, reset the view, or save a figure. Raw magnitude is dB relative to one detector count, **not** calibrated return loss or insertion loss. Raw phase is the angle of the differential detector I/Q vector.

For a relative transmission measurement, sweep a through connection and click **Use as reference**. Insert the DUT and run another sweep with identical settings. Both magnitude and phase now show the complex ratio to the through trace. A reference is only used on its original source, mode and grid, stays in memory, and can be cleared at any time. A zero denominator produces gaps. Export CSV includes frequency in Hz, original I/Q and the plotted values. There is no open/short/load calibration, calibrated impedance, or SWR calculation.

If acquisition fails, check the USB connection, close other serial apps and retry; restart TinyBench to refresh the list of ports. Failed sweeps leave the last successful trace intact.

## Development and verification

Run `.\.venv\Scripts\python -m unittest discover -s tests -v`. Offline tests do not access serial ports. Protocol reference: dl2sba/vnaJ, commit `dd4baf66c768ce0013a93a763334591a8335c62b`, classes `VNADriverSerialTiny`, `VNADriverSerialTinyDIB`, and `VNADriverSerialBase`. The driver uses default frequency correction and prescaler. Hardware smoke test: COM32, firmware Tiny V1.0, 51-point reflection and transmission acquisitions over 10-11 MHz. This verifies communications, not RF accuracy.
