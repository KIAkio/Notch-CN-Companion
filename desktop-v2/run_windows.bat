@echo off
cd /d "%~dp0"
py -3.12 -c "import tkinter" >nul 2>&1
if not errorlevel 1 goto runpy
python -c "import tkinter" >nul 2>&1
if not errorlevel 1 goto runpython
echo Python 3.12 with Tkinter is required.
echo Install Python 3.12 x64 from python.org and enable Add Python to PATH.
pause
exit /b 1
:runpy
py -3.12 -c "import pywinauto" >nul 2>&1
if errorlevel 1 (
  echo Installing optional Windows UI Automation support...
  py -3.12 -m pip install --user pywinauto
)
py -3.12 app.py
goto finish
:runpython
python -c "import pywinauto" >nul 2>&1
if errorlevel 1 (
  echo Installing optional Windows UI Automation support...
  python -m pip install --user pywinauto
)
python app.py
:finish
if errorlevel 1 pause
