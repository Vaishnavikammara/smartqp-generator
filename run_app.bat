@echo off
cd /d "%~dp0"
rem OTP verification is ON
set SMARTQP_DISABLE_OTP=false
call run.bat
