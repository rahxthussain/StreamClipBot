@echo off
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"

echo ============================================================
echo   StreamClipBot Open-Source - Windows Portable Setup
echo ============================================================
echo.

set "PY_CMD="
where python >nul 2>&1
if %errorlevel%==0 (
    set "PY_CMD=python"
) else (
    where py >nul 2>&1
    if %errorlevel%==0 (
        set "PY_CMD=py -3"
    )
)

if "%PY_CMD%"=="" (
    echo [ERROR] Python 3.10+ was not found in PATH.
    echo Please install Python from https://www.python.org/downloads/
    echo Make sure to check "Add python.exe to PATH" during installation.
    pause
    exit /b 1
)

echo [1/4] Detected Python:
%PY_CMD% --version

if not exist "%~dp0.venv\Scripts\python.exe" (
    echo.
    echo [2/4] Creating local virtual environment in .venv ...
    %PY_CMD% -m venv "%~dp0.venv"
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
) else (
    echo.
    echo [2/4] Reusing existing virtual environment at .venv
)

echo.
echo [3/4] Installing / upgrading dependencies from requirements.txt ...
"%~dp0.venv\Scripts\python.exe" -m pip install --upgrade pip
"%~dp0.venv\Scripts\python.exe" -m pip install -r "%~dp0requirements.txt"
if errorlevel 1 (
    echo [ERROR] Dependency installation failed. Check internet connection and Python version.
    pause
    exit /b 1
)

if not exist "%~dp0credentials" mkdir "%~dp0credentials"
if not exist "%~dp0outputs" mkdir "%~dp0outputs"
if not exist "%~dp0work" mkdir "%~dp0work"
if not exist "%~dp0build" mkdir "%~dp0build"

echo.
echo [4/4] Checking FFmpeg availability ...
where ffmpeg >nul 2>&1
if %errorlevel%==0 (
    ffmpeg -version | findstr /B /C:"ffmpeg version"
) else (
    echo [WARN] FFmpeg was not found in PATH!
    echo        Local clipping requires FFmpeg. Install it via:
    echo        winget install Gyan.FFmpeg
    echo        or download from https://ffmpeg.org/download.html
)

echo.
echo ============================================================
echo   Setup Complete!
echo   - Launch Studio UI : open_kaggle_studio.bat
echo   - Launch Desktop   : run_streamclipbot.bat
echo ============================================================
if /I not "%~1"=="--no-pause" pause
endlocal
