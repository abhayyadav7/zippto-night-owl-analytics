@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
where py >nul 2>&1
if not errorlevel 1 py -3.12 -m venv .venv
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if not exist ".venv\Scripts\python.exe" exit /b 1
:install
".venv\Scripts\python.exe" -m pip install -r requirements.txt -r requirements-api.txt -r models.txt || exit /b 1
".venv\Scripts\python.exe" -m pip check || exit /b 1
echo Ready. Run Start.bat
