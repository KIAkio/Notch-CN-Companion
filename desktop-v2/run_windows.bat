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
py -3.12 app.py
goto finish
:runpython
python app.py
:finish
if errorlevel 1 pause
