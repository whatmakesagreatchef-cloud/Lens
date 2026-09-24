@echo off
title Chef Vision
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo  Chef Vision is not installed yet. Double-click install.bat first.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m chef_vision
if errorlevel 1 (
    echo.
    echo  Chef Vision stopped with an error. Details are in logs\chef_vision.log
    pause
)
