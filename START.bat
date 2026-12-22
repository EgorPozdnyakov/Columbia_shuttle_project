@echo off
setlocal
cd /d "%~dp0"
set "PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python"
set "PYTHONDONTWRITEBYTECODE=1"
if exist ".venv\Scripts\python.exe" goto check_deps
py -m venv .venv
if errorlevel 1 goto failed
goto install
:check_deps
".venv\Scripts\python.exe" -c "import numpy, matplotlib, krpc; assert krpc.__version__ == '0.8.0'" >nul 2>nul
if not errorlevel 1 goto check
:install
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
:check
".venv\Scripts\python.exe" -c "import tkinter, panel, autopilot.mission, autopilot.ascent, autopilot.guidance, autopilot.telemetry, model.data, model.physics, model.plots; print('Python and project imports OK')"
if errorlevel 1 goto failed
if /i "%~1"=="--check" exit /b 0
if not exist ".venv\Scripts\pythonw.exe" goto failed
start "" ".venv\Scripts\pythonw.exe" "%~dp0panel.py"
exit /b 0
:failed
echo Startup failed. Check Python 3.10+ and the virtual environment.
if /i not "%~1"=="--check" pause
exit /b 1
