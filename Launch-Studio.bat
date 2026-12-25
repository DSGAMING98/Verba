@echo off
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
python -m verba studio
if errorlevel 1 pause
