@echo off
title Push SmartQP to GitHub (Vaishnavikammara)
echo ========================================================
echo   Push SmartQP to GitHub: Vaishnavikammara
echo ========================================================
echo.
echo Step 1: Make sure the empty repository "smartqp-generator" 
echo         is created on: https://github.com/new
echo.
echo Step 2: Generate a GitHub Personal Access Token (classic):
echo         Go to: https://github.com/settings/tokens
echo         Check the "repo" checkbox and click "Generate token".
echo.
set /p GITHUB_TOKEN="Enter your GitHub Token: "
if "%GITHUB_TOKEN%"=="" (
    echo No token entered. Exiting.
    pause
    exit /b
)

echo.
echo Pushing code to https://github.com/Vaishnavikammara/smartqp-generator.git ...
echo.
"%~dp0bin\git\cmd\git.exe" push https://%GITHUB_TOKEN%@github.com/Vaishnavikammara/smartqp-generator.git main

if %ERRORLEVEL% equ 0 (
    echo.
    echo ========================================================
    echo SUCCESS! Code successfully pushed to GitHub:
    echo https://github.com/Vaishnavikammara/smartqp-generator
    echo ========================================================
    echo.
    echo Now go to https://dashboard.render.com/select-repo?type=web
    echo Select "smartqp-generator" and click Deploy!
    echo Your permanent link will be: https://smartqp-generator.onrender.com
) else (
    echo.
    echo Push encountered an error. Please ensure:
    echo 1. The repository https://github.com/Vaishnavikammara/smartqp-generator exists.
    echo 2. Your token has the 'repo' permission checked.
)
pause
