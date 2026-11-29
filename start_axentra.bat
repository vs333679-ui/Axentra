@echo off
title AXENTRA - Intelligent Workplace Platform
color 0b
echo ======================================================================
echo           AXENTRA - Work Smarter. Decide Better.
echo               Local Development Server Launcher
echo ======================================================================
echo.

:: Change directory to project root
cd /d "%~dp0"

:: 1. Locate Python 3.15 executable
set "PYTHON_EXE="
if exist "C:\Users\vs333\AppData\Local\Python\bin\python.exe" (
    set "PYTHON_EXE=C:\Users\vs333\AppData\Local\Python\bin\python.exe"
) else (
    where python >nul 2>nul
    if not errorlevel 1 (
        set "PYTHON_EXE=python"
    ) else (
        where py >nul 2>nul
        if not errorlevel 1 (
            set "PYTHON_EXE=py"
        )
    )
)

if "%PYTHON_EXE%"=="" (
    color 0c
    echo [ERROR] Python was not found on your system!
    echo Please ensure Python is installed and added to PATH.
    echo.
    pause
    exit /b 1
)

echo [OK] Using Python: %PYTHON_EXE%
%PYTHON_EXE% --version
echo.

:: 2. Ensure environment file exists
if not exist ".env" (
    if exist ".env.example" (
        echo [INFO] Creating .env from .env.example template...
        copy /y ".env.example" ".env" >nul
    )
)
if not exist "backend\.env" (
    if exist ".env" (
        copy /y ".env" "backend\.env" >nul
    )
)

:: 3. Launch the Flask Backend
echo [INFO] Starting AXENTRA Flask Backend Server...
echo [INFO] Local API: http://127.0.0.1:5000
echo [INFO] Health Check: http://127.0.0.1:5000/api/health
echo.
echo Press Ctrl+C in this window to stop the server at any time.
echo ======================================================================
echo.

:: Automatically open login page in default browser after 1 second
start "" "%~dp0login.html"

:: Run the Flask app
"%PYTHON_EXE%" backend\app.py

pause
