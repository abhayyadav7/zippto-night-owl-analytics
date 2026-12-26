@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" call Setup.bat
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m pytest -q
exit /b %errorlevel%
