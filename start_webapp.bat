@echo off
setlocal
cd /d "%~dp0"

if exist ".env" (
    for /f "usebackq eol=# tokens=1,* delims==" %%A in (".env") do (
        if not "%%A"=="" if not defined %%A set "%%A=%%B"
    )
)

if not exist ".venv\Scripts\python.exe" (
    echo Virtual environment not found. Running setup.bat...
    call setup.bat --no-pause
    if not exist ".venv\Scripts\python.exe" exit /b 1
)

if not defined PORT set "PORT=8000"
if not defined HOST set "HOST=127.0.0.1"

echo Starting CV Parser web app at http://%HOST%:%PORT%
echo Candidate page: http://127.0.0.1:%PORT%/apply
echo Admin page:     http://127.0.0.1:%PORT%/admin
echo Press Ctrl+C to stop the server.
".venv\Scripts\python.exe" -m uvicorn main:application --host %HOST% --port %PORT% --reload
set "EXIT_CODE=%ERRORLEVEL%"
endlocal & exit /b %EXIT_CODE%
