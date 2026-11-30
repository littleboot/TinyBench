@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\pythonw.exe (
  echo Install dependencies first - see README.md.
  pause
  exit /b 1
)
start "TinyBench" .venv\Scripts\pythonw.exe -m tinybench
