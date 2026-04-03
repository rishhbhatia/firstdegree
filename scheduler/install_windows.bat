@echo off
REM LinkedIn Outreach — Windows Task Scheduler installer
REM Registers a daily task that runs run.py at 12:00 PM every day.
REM Run this script from a Command Prompt (no elevation required for the
REM current user's task store).

schtasks /create /tn "LinkedIn Outreach" /tr "python.exe \"%~dp0..\run.py\"" /sc daily /st 12:00 /f

if %ERRORLEVEL% equ 0 (
    echo.
    echo Task "LinkedIn Outreach" registered successfully.
    echo It will run python.exe run.py daily at 12:00 PM.
    echo.
    echo To verify:   schtasks /query /tn "LinkedIn Outreach"
    echo To remove:   schtasks /delete /tn "LinkedIn Outreach" /f
) else (
    echo.
    echo ERROR: Failed to register the scheduled task.
    echo Make sure Python is on your PATH and try again.
)
