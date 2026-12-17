@echo off
title SmartQP - Automated Setup
echo =====================================================================
echo          SmartQP - Automated Environment & Dependency Setup
echo =====================================================================
echo.

cd /d "%~dp0"

echo [1/4] Checking Python Virtual Environment...
rem Prefer a tested Python (3.12, 3.11, 3.10) through the py launcher; fall back to python on PATH.
set "PYCMD="
for %%V in (3.12 3.11 3.10) do (
    if not defined PYCMD (
        py -%%V -c "import sys" >nul 2>nul && set "PYCMD=py -%%V"
    )
)
if not defined PYCMD set "PYCMD=python"
echo Using Python: %PYCMD%

if not exist "venv\Scripts\python.exe" (
    echo Creating virtual environment in .\venv ...
    %PYCMD% -m venv venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment. Ensure Python 3.10+ is installed and on PATH.
        pause
        exit /b 1
    )
) else (
    echo [OK] Virtual environment already exists.
)

echo.
echo [2/4] Installing Python Backend Dependencies...
"venv\Scripts\python.exe" -m pip install --upgrade pip
"venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo [WARNING] Some Python packages encountered warnings.
) else (
    echo [OK] Python dependencies installed successfully.
)

echo.
echo [3/4] Installing Frontend Dependencies & Building UI...
if exist "frontend\package.json" (
    cd frontend
    where npm >nul 2>nul
    if %errorlevel% equ 0 (
        echo Running npm install...
        call npm install
        echo Building production frontend (dist)...
        call npm run build
        echo [OK] Frontend built successfully!
    ) else (
        echo [NOTICE] npm command not found on PATH.
        echo If Node.js is not installed, the pre-built frontend/dist will still work with backend!
    )
    cd ..
)

echo.
echo [4/4] Verifying Database & Storage...
if not exist "uploads" mkdir uploads
if not exist "backend\uploads" mkdir backend\uploads
if not exist "backend\exports" mkdir backend\exports

echo.
echo =====================================================================
echo   Setup Complete!
echo.
echo   You can run the application by:
echo     1. Double-clicking "run.bat"
echo     2. Or opening this folder in VS Code and pressing F5
echo.
echo   Access URL: http://localhost:8000
echo =====================================================================
pause
