@echo off
rem iciici Forge installer: downloads install.ps1 from the latest GitHub release and runs it.
rem To install from another place, set FORGE_REPO=owner/name first.
title iciici Forge
if "%FORGE_REPO%"=="" set "FORGE_REPO=ivanivanpao/iciici-forge"
rem Started from PowerShell 7, this variable makes Windows PowerShell load the wrong modules.
set "PSModulePath="
set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
set "F=%~dp0install.ps1"
if exist "%F%" goto run
set "F=%TEMP%\iciici-forge-install.ps1"
"%SystemRoot%\System32\curl.exe" -fsSL --proto =https --proto-redir =https -o "%F%" "https://github.com/%FORGE_REPO%/releases/latest/download/install.ps1"
if errorlevel 1 (
  echo.
  echo Download failed. Please check your network and try again.
  pause
  exit /b 1
)
:run
rem Keep the next line as ONE line: an update may replace this file while it is running.
"%PS%" -NoProfile -ExecutionPolicy Bypass -File "%F%" %* && (echo. & pause & exit /b 0) || (echo. & pause & exit /b 1)
