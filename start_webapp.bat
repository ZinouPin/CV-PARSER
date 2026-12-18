@echo off
setlocal
cd /d "%~dp0"

if not defined PORT set "PORT=8000"

if not exist ".venv\Scripts\python.exe" (
    echo ERROR: .venv\Scripts\python.exe was not found. Create the virtual environment and install requirements first.
    exit /b 1
)

echo Starting CV Parser web app at http://127.0.0.1:%PORT%
echo Press Ctrl+C to stop the server.
".venv\Scripts\python.exe" -m uvicorn api:app --host 127.0.0.1 --port %PORT% --reload
set "EXIT_CODE=%ERRORLEVEL%"
endlocal & exit /b %EXIT_CODE%
