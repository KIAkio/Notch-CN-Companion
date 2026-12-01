@echo off
cd /d "%~dp0"
py -3.12 -c "import tkinter" >nul 2>&1
if not errorlevel 1 goto usepy
python -c "import tkinter" >nul 2>&1
if not errorlevel 1 goto usepython
echo Python 3.12 with Tkinter is required.
pause
exit /b 1
:usepy
set "PY=py -3.12"
goto install
:usepython
set "PY=python"
:install
%PY% -m pip install --upgrade pyinstaller
if errorlevel 1 goto fail
%PY% -m PyInstaller --noconfirm --clean --onefile --windowed --name NotchCNCompanion --add-data "..\docs\glossary\Notch_CN_Companion_Glossary_V1.2.csv;docs\glossary" app.py
if errorlevel 1 goto fail
echo Build complete: dist\NotchCNCompanion.exe
pause
exit /b 0
:fail
echo Build failed. Check the error above.
pause
exit /b 1
