@echo off
setlocal
rem Open pages batch – opens candidate and admin pages in the default browser.
rem Usage: open_pages.bat [base_url]
rem Default base URL is http://127.0.0.1:8000 if no argument is given.

rem -- Determine the base URL (first argument, if any) -----------------
set "BASE_URL=%~1"
if "%BASE_URL%"=="" (
    set "BASE_URL=http://127.0.0.1:8000"
)
rem Strip trailing slash if present
if /i "%BASE_URL:~-1%"=="%" set "BASE_URL=%BASE_URL:~0,-1%"

rem -- Open the candidate page ---------------------------------------
echo Opening candidate page: %BASE_URL%/apply
start "" "%BASE_URL%/apply"
timeout /t 1 /nobreak >nul

rem -- Open the admin page -------------------------------------------
echo Opening admin page: %BASE_URL%/admin
start "" "%BASE_URL%/admin"
timeout /t 1 /nobreak >nul

rem -- Keep the cmd window open for inspection -----------------------
pause
