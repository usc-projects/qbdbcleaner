@echo off
setlocal
cd /d "%~dp0"

echo ==========================================
echo Building qBittorrent Database Cleaner
echo ==========================================
echo.

py -m nuitka --version >nul 2>&1
if errorlevel 1 (
    echo Nuitka is not installed. Installing it...
    py -m pip install --upgrade nuitka
    if errorlevel 1 (
        echo ERROR: Could not install Nuitka.
        pause
        exit /b 1
    )
)

py -m nuitka ^
  --onefile ^
  --windows-console-mode=force ^
  --assume-yes-for-downloads ^
  --output-filename=qbdbcleaner.exe ^
  qbdbcleaner.py

if errorlevel 1 (
    echo.
    echo BUILD FAILED.
    pause
    exit /b 1
)

echo.
echo BUILD COMPLETE:
echo %~dp0qbdbcleaner.exe
pause
