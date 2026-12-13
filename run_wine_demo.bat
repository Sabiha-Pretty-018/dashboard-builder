@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" call setup_windows.bat
if not exist ".venv\Scripts\python.exe" exit /b 1
call ".venv\Scripts\activate.bat"
python scripts\generate_app.py --data datasets\wine.csv --config examples\wine_dashboard.json --output-dir generated\wine --overwrite
if errorlevel 1 goto :error
python scripts\verify_app.py --app-dir generated\wine
if errorlevel 1 goto :error
python -m streamlit run generated\wine\dashboard_app.py --server.address=127.0.0.1 --browser.gatherUsageStats=false
exit /b 0
:error
echo Dashboard generation or verification failed. Review the error above.
pause
exit /b 1
