@echo off
setlocal
cd /d "%~dp0" || exit /b 1
echo Make sure you exited the old JARVIS orb before updating.
if not exist ".git" goto no_clone
git symbolic-ref --quiet --short HEAD | findstr /x /c:"main" >nul
if errorlevel 1 goto wrong_branch
git diff --quiet HEAD --
if errorlevel 1 goto dirty
rem Read this block before Git can update this script on disk.
(
  git pull --ff-only origin main
  if errorlevel 1 (
    echo Update stopped. Check the Git message above. No reset was attempted.
    pause
    exit /b 1
  )
  git log -1 --oneline
  call "%~dp0Start-Floating-Jarvis.bat"
  if errorlevel 1 exit /b 1
  exit /b 0
)
:no_clone
echo Downloaded ZIP folders cannot use git pull. Follow the first-install command in README.md.
pause
exit /b 1
:wrong_branch
echo This updater needs Git for Windows and the main branch. Check git status.
pause
exit /b 1
:dirty
echo Local edits found. Save or commit your changes before updating. No files were reset.
pause
exit /b 1
