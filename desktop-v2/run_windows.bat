@echo off
cd /d "%~dp0"
py -3 -c "import tkinter" >nul 2>&1
if not errorlevel 1 goto runpy
python -c "import tkinter" >nul 2>&1
if not errorlevel 1 goto runpython
echo Python 3 with Tkinter is required.
pause
exit /b 1
:runpy
py -3 app.py
goto finish
:runpython
python app.py
:finish
if errorlevel 1 pause
