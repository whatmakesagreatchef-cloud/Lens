@echo off
title Chef Vision - Install
cd /d "%~dp0"
echo.
echo  =============================================
echo   Installing Chef Vision. This takes 1-3 minutes.
echo  =============================================
echo.

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
    where python >nul 2>nul && set "PY=python"
)
if not defined PY (
    echo  Python was not found.
    echo  Install Python 3.12 from https://www.python.org/downloads/
    echo  and tick "Add python.exe to PATH" during setup. Then run this again.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo  Creating a private Python environment...
    %PY% -m venv .venv
    if errorlevel 1 (
        echo  Could not create the environment. See README.md, Troubleshooting.
        pause
        exit /b 1
    )
)

echo  Installing packages...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo  Package install failed. Check your internet connection and try again.
    pause
    exit /b 1
)

if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo  Created your settings file: .env
)

echo.
echo  =============================================
echo   Done! Next:
echo    1. Notepad will open your .env settings file.
echo    2. Paste your API key after ANTHROPIC_API_KEY=
echo    3. Save and close Notepad.
echo    4. Double-click start_chef_vision.bat
echo  =============================================
echo.
pause
notepad ".env"
