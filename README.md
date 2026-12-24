# TinyBench

TinyBench is a desktop replacement for [vna/J](https://github.com/dl2sba/vnaJ) for measuring antennas and other RF devices with the miniVNA tiny vector network analyzer. Capture reflection and transmission sweeps, compare antenna measurements, or try the same workflow without hardware using the built-in simulator.

![TinyBench comparing two Wi-Fi antenna reflection sweeps with a frequency marker](docs/screenshots/reflection_magnitude_wifi_ant_2sweeps_marker_example.jpg)

![Smith chart comparing two Wi-Fi antenna sweeps with a frequency marker](docs/screenshots/reflection_smith_chart_wifi_ant_2sweeps_marker_example.jpg)

## Quick start (Windows)

Tested with Python 3.14 and Tk. From the project folder, run these commands in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m tinybench
```

After setup, double-click `TinyBench.cmd` to launch. Select the simulator to explore the UI, or connect the miniVNA tiny over USB and select its COM port. Close vna/J or any other app using that port first.

TinyBench automatically loads the most recent valid saved calibration on startup, including its source and sweep grid. To turn this off, open the gear menu in the top-right corner and uncheck **Load most recent calibration on startup**.

## Compare two antennas

1. Select **Reflection** and set the sweep range and point count. For 2.4 GHz Wi-Fi, try **2400–2483.5 MHz**. The instrument's 3 GHz upper limit rules out 5 and 6 GHz Wi-Fi measurements.
2. Choose **Calibrate: Open / Short / Load**. Capture each standard at the cable end where the antenna will connect, using a 50-ohm load. Select **Save and activate**.
3. Connect the first unpowered antenna, name the sweep, and run it. Repeat with the second antenna, keeping the cable, sweep settings, and antenna placement consistent.
4. Overlay the traces and use a marker to compare them at the same frequency. More negative calibrated S11 indicates less reflection, not higher antenna gain. Use **VSWR** or **Smith chart** for another view of the match.

Export the plotted data to CSV before closing: sweeps last only for the session. Saved calibrations can be reused with the same instrument, cable setup, and sweep grid. For transmission comparisons, use a through sweep as the reference rather than a reflection calibration.

## Tests

Run the offline test suite without connecting an instrument:

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
```

## Acknowledgments

TinyBench was developed with help from the GPT Astra 6.2 agent.
