@echo off
cd /d "%~dp0"
echo Checking Python 3.12...
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 goto fail
)
echo Checking requirements...
if not exist ".venv\jarvis-requirements.txt" goto install
fc /b "requirements.txt" ".venv\jarvis-requirements.txt" >nul
if errorlevel 1 goto install
".venv\Scripts\python.exe" -c "import requests, sounddevice, pygame, tkinter" >nul 2>nul
if not errorlevel 1 goto start_app
:install
echo Installing required libraries...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
copy /y "requirements.txt" ".venv\jarvis-requirements.txt" >nul
:start_app
echo Starting floating JARVIS...
start "" ".venv\Scripts\pythonw.exe" "%~dp0floating.py"
if errorlevel 1 goto fail
exit /b 0
:fail
echo Setup failed. Check the message above.
pause
exit /b 1
