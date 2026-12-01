@echo off
cd /d "%~dp0"
python -m pip install --upgrade pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --windowed --name NotchCNCompanion --add-data "..\docs\glossary\Notch_CN_Companion_Glossary_V1.2.csv;docs\glossary" app.py
echo.
echo 打包完成后，程序位于 dist\NotchCNCompanion.exe
pause
