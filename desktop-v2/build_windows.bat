@echo off
cd /d "%~dp0"
set "PY=python"
py -3 -c "import tkinter" >nul 2>&1
if not errorlevel 1 set "PY=py -3"
%PY% -m pip install pyinstaller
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
