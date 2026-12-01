@echo off
cd /d "%~dp0"
python app.py
if errorlevel 1 (
  echo.
  echo 启动失败。请确认已安装 Python 3，并在安装时勾选 Add Python to PATH。
  pause
)
