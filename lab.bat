@echo off
cd /d "%~dp0"
python "%~dp0lab.py" %*
if errorlevel 1 pause
