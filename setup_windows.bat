@echo off
setlocal
cd /d "%~dp0"

echo [1/3] Checking Python...
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 --version
    if not exist ".venv\Scripts\python.exe" py -3 -m venv .venv
) else (
    python --version
    if not exist ".venv\Scripts\python.exe" python -m venv .venv
)
if errorlevel 1 goto :error
".venv\Scripts\python.exe" -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)"
if errorlevel 1 (
    echo Python 3.10 or newer is required.
    goto :error
)

echo [2/3] Activating project environment...
call ".venv\Scripts\activate.bat"
if errorlevel 1 goto :error

echo [3/3] Installing required packages...
python -m pip install --upgrade pip
if errorlevel 1 goto :error
python -m pip install -r requirements.txt
if errorlevel 1 goto :error

echo.
echo Setup completed successfully.
echo Next: run run_iris_demo.bat or run_wine_demo.bat.
pause
exit /b 0

:error
echo.
echo Setup failed. Check the error above and confirm Python 3.10+ is installed.
pause
exit /b 1
