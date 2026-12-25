@echo off
chcp 65001 >nul
title iciici Forge
rem 雙擊這個檔案啟動圖形化介面（用專案的 .venv 執行）
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo 找不到 .venv。請先依 README 的「安裝」建立虛擬環境。
  echo Can't find .venv. Please create the virtual environment first, see README.en.md.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" gui\server.py %*
pause
