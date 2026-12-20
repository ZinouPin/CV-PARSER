@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo ============================================
echo  CV Parser - one-click setup
echo ============================================

if exist ".venv\Scripts\python.exe" goto install_requirements

call :find_python
if defined PY_EXE goto create_venv

echo Python was not found. Installing Python 3.12 for the current user...
where winget >nul 2>nul
if not errorlevel 1 (
    winget install --id Python.Python.3.12 -e --scope user --accept-package-agreements --accept-source-agreements --disable-interactivity
) else (
    echo winget is not available; downloading the Python installer from python.org...
    curl.exe -fsSL -o "%TEMP%\python-3.12.10-amd64.exe" "https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe"
    if errorlevel 1 goto failed
    "%TEMP%\python-3.12.10-amd64.exe" /quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1
)
call :find_python
if not defined PY_EXE goto failed

:create_venv
echo Creating virtual environment in .venv ...
"%PY_EXE%" -m venv .venv
if errorlevel 1 goto failed

:install_requirements
if not exist ".venv\Scripts\python.exe" goto failed
echo Installing requirements...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed

echo.
echo Setup complete. Start the app with start_webapp.bat or open_pages.bat.
if not "%~1"=="--no-pause" pause
exit /b 0

:failed
echo.
echo Setup failed. Check the messages above and try again.
pause
exit /b 1

:find_python
set "PY_EXE="
for %%P in (
    "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python310\python.exe"
    "C:\Python312\python.exe"
    "C:\Python311\python.exe"
) do (
    if not defined PY_EXE if exist %%~P set "PY_EXE=%%~P"
)
if defined PY_EXE call :validate_python
if defined PY_EXE exit /b 0

where py >nul 2>nul
if not errorlevel 1 (
    for /f "delims=" %%P in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do (
        if not defined PY_EXE set "PY_EXE=%%P"
    )
)
if defined PY_EXE call :validate_python
if defined PY_EXE exit /b 0

where python >nul 2>nul
if not errorlevel 1 (
    for /f "delims=" %%P in ('python -c "import sys; print(sys.executable)" 2^>nul') do (
        if not defined PY_EXE set "PY_EXE=%%P"
    )
)
if defined PY_EXE call :validate_python
exit /b 0

:validate_python
if not defined PY_EXE exit /b 0
"%PY_EXE%" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if errorlevel 1 set "PY_EXE="
exit /b 0
