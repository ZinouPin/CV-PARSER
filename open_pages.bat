@echo off
setlocal
rem Opens the candidate and admin pages in the default browser.
rem Starts the local server first when it is not already running.
rem Usage: open_pages.bat [base_url]

rem A double-clicked batch file can lose its console the moment the script
rem ends, so the real work runs in a console that is kept open.
if /i "%~1"=="--open" goto open
set "OPEN_PAGES_BASE=%~1"
start "Open pages" cmd /k call "%~f0" --open
goto :eof

:open
title Open pages
cd /d "%~dp0"
set "OPEN_PAGES_BASE_ARG=%OPEN_PAGES_BASE%"
if exist ".env" (
    for /f "usebackq eol=# tokens=1,* delims==" %%A in (".env") do (
        if not "%%A"=="" if not defined %%A set "%%A=%%B"
    )
)
if not defined PORT set "PORT=8000"
if not defined HOST set "HOST=127.0.0.1"

if not exist ".venv\Scripts\python.exe" (
    echo Virtual environment not found. Running setup.bat...
    call setup.bat --no-pause
)

set "BASE_URL=%OPEN_PAGES_BASE_ARG%"
if "%BASE_URL%"=="" set "BASE_URL=%~2"
if "%BASE_URL%"=="" set "BASE_URL=http://127.0.0.1:%PORT%"
:strip_slash
if "%BASE_URL:~-1%"=="/" set "BASE_URL=%BASE_URL:~0,-1%"
if "%BASE_URL:~-1%"=="/" goto strip_slash

rem Start the local server only for the local address this script manages.
if /i not "%BASE_URL%"=="http://127.0.0.1:%PORT%" goto open_pages
netstat -ano | findstr /r /c:":%PORT% .*LISTENING" >nul 2>nul
if not errorlevel 1 goto open_pages
if not exist ".venv\Scripts\python.exe" goto no_python
if not defined ADMIN_TOKEN set "ADMIN_TOKEN=admin"
echo Starting the server at http://127.0.0.1:%PORT% ...
echo Admin token: %ADMIN_TOKEN%
start "CV Parser server" /min cmd /c ".venv\Scripts\python.exe -m uvicorn main:application --host %HOST% --port %PORT%"
set "TRIES=0"
:wait_server
timeout /t 1 /nobreak >nul 2>nul
netstat -ano | findstr /r /c:":%PORT% .*LISTENING" >nul 2>nul
if not errorlevel 1 goto open_pages
set /a TRIES+=1
if %TRIES% lss 20 goto wait_server
echo The server did not start in time. Check the minimized server window.
goto open_pages

:no_python
echo .venv\Scripts\python.exe was not found. Start the server as usual, then run this file again.

:open_pages
echo Opening %BASE_URL%/apply
start "" "%BASE_URL%/apply"
timeout /t 1 /nobreak >nul 2>nul
echo Opening %BASE_URL%/admin
start "" "%BASE_URL%/admin"
echo.
echo Pages opened.
pause
