# TinyBench

A Python desktop sweep viewer for the miniVNA tiny. Double-click `TinyBench.cmd` in this prepared workspace. Close vna/J first so COM32 is free. Temperature monitoring starts automatically. Frequency sweeps run only on request; the port is released between operations.

## Fresh installation (Windows PowerShell)

Tested with Python 3.14 on Windows, with Tk installed.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m tinybench
```

## Measuring

### Comparing 2.4 GHz antennas

1. Select COM32, Reflection, and the desired sweep grid. The default is 2000-3000 MHz (2-3 GHz). For a closer look at 2.4 GHz Wi-Fi, enter 2400-2483.5 MHz before calibrating. The Tiny is limited to 3 GHz: it cannot test 5 or 6 GHz Wi-Fi.
2. Click **Calibrate: Open / Short / Load**. Connect a standard at the end of the actual test cable/adapters, then click its capture button. Capture Open, Short and Load in any order; click again to retake. Choose **Save and activate** when all three are captured. Use a suitable RF calibration kit with a 50-ohm load. The model assumes ideal standards; it does not compensate kit-specific delay or parasitics. Do not use a loose wire as a GHz short.
3. Connect the first disconnected, unpowered antenna at that same plane. Enter a recognizable name and run a sweep. Repeat for the other antennas without changing the cable, settings, mounting, or nearby objects. Recalibrate if the setup changes. As a sanity check, measure an independent known termination before comparing unknowns.
4. The list retains each sweep. Select any row to plot all measurements with the same source, mode, frequency grid and calibration. Set a row as reference to mark it with a dashed line. **Difference to reference** shows the complex ratio in dB and phase; negative dB means less reflected amplitude than the reference for calibrated reflection. **Magnitude** and **VSWR** remain absolute views. Values above unity reflection are not clipped into plausible passive VSWR readings.
5. Compare match across your operating channels, not just at the deepest dip. Lower S11 (more negative dB) and VSWR closer to 1 indicate less reflection. They do not measure antenna gain, radiation efficiency, coverage or throughput. Export plotted CSV before closing; measurement captures are session-only; saved calibrations survive restart. The simulator supports the complete workflow without hardware.

Transmission mode still supports raw overlays and through-reference ratios; OSL applies to reflection only. Without calibration the magnitude is in dB relative to one detector count, not S11. An undefined ratio gives a gap and a true zero magnitude corresponds to minus infinity dB.

If acquisition fails, check the USB connection, close other serial apps and retry; restart TinyBench to refresh the list of ports. Failed sweeps leave the last successful trace intact.

## Development and verification

Run `.\.venv\Scripts\python -m unittest discover -s tests -v`. Offline tests do not access serial ports. Protocol reference: dl2sba/vnaJ, commit `dd4baf66c768ce0013a93a763334591a8335c62b`, classes `VNADriverSerialTiny`, `VNADriverSerialTinyDIB`, and `VNADriverSerialBase`. The driver uses default frequency correction and prescaler. Hardware smoke test: COM32, firmware Tiny V1.0, 51-point reflection and transmission acquisitions over 10-11 MHz. This verifies communications, not RF accuracy.

## Calibration library and Smith chart

Use **Stored calibrations...** to inspect saved profiles and load one. Loading sets the source, Reflection mode and exact sweep grid to match the saved profile. Windows profiles are stored under `%LOCALAPPDATA%\TinyBench\calibrations`. Filenames include local date, time with UTC offset, temperature in Celsius, and an ID. The temperature is the instrument reading at save time, not ambient temperature. If unavailable, enter a known temperature manually or cancel; the profile records its source. Use saved calibrations only with the same instrument, cables, adapters and calibration plane. Loading affects future sweeps only.

Choose **Smith chart** from the plot selector to overlay calibrated reflection traces on the 50-ohm impedance grid. Grid labels are normalized impedance; the center is a 50-ohm match. The selected reference is dashed, not divided out. CSV in this view exports S11 real and imaginary parts per frequency.

### Precision captures

Calibration defaults to 16 complete sweeps per standard; choose 1, 4, 8, 16, 32 or 64 before each capture. Each frequency bin is vector-averaged (complex I/Q) before solving OSL. Progress counts completed sweeps, with remaining time estimated after the first. Stop takes effect after the current sweep. A stopped or failed retake never replaces a completed capture. Profiles also record the sweep count and pooled repeat-to-repeat RMS spread in detector counts for each standard. Spread describes repeatability, not absolute accuracy; one sweep has no spread estimate. More repeats do not correct cable motion, temperature drift or ideal-standard model errors. Use a stable setup and an independent check standard at the antenna plane. Increase point count before calibrating if you need a finer frequency grid; averaging alone does not add frequency resolution.

### Choosing a sweep grid

Choose **Points** to enter a count, **Step size** to enter the desired spacing in kHz, or **Max accuracy** for the densest supported grid (up to 2001 points, minimum 10 Hz spacing) and a default of 64 calibration sweeps per standard. Step size must divide the span exactly, be a multiple of 0.01 kHz, and fit in 2001 points. The grid summary shows the resulting point count and nominal spacing. For example, 2000-3000 MHz at 500 kHz yields 2001 points. Changing grids requires a matching calibration. The maximum preset prioritizes resolution and calibration repeatability over speed; it does not guarantee absolute accuracy or average the DUT measurement itself.

### Device temperature

TinyBench polls the selected source about every five seconds, sharing the serial worker with acquisitions. The main window and calibration dialog show instrument temperature, signed change over 60 seconds, and peak-to-peak range. **Stable** means the observed range was at most 0.3 °C over a full minute. This is a practical indicator, not an RF accuracy specification. Switching sources, failed reads, or gaps longer than 15 seconds require a fresh minute of history.

### Plot visibility and automatic checks

Use the magnitude and phase checkboxes independently. Under **Automatic checks...**, choose a preset or edit the check band and limits. Settings apply to this session and do not change the sweep. Reflection checks use calibrated S11: a minimum return loss of 10 dB means S11 must stay at or below -10 dB. Bandwidth is the longest continuous interval meeting that threshold, estimated by interpolating magnitude between sweep samples. Transmission insertion loss uses a separate, matching through sweep set as the reference; it does not measure antenna radiation efficiency. Results update for the selected measurement. A partial sweep or unsupported 5 GHz band cannot pass.

Use **Axis scaling...** for fixed frequency, magnitude and phase limits. Leave both fields blank for Auto. Display limits do not change acquired data or acceptance checks. For calibrated passive antennas, S11 is typically negative in dB; return loss has the opposite sign. Raw detector dB are not S11.

TinyBench starts in a maximized Windows window with its title bar and taskbar available. F11 toggles optional borderless fullscreen; Esc exits it. On a transient calibration read failure, TinyBench retries the failed sweep up to twice. Only complete frames enter the average; retry counts are saved with the capture statistics.
