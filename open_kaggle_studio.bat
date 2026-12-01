@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "STUDIO_SCRIPT=%~dp0kaggle_studio\kaggle_studio_app.py"
if not exist "%STUDIO_SCRIPT%" (
    echo [ERROR] Missing "%STUDIO_SCRIPT%".
    pause
    exit /b 1
)

set "CHECK_IMPORTS=import customtkinter, requests, google_auth_oauthlib, googleapiclient, PIL"

if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" -c "%CHECK_IMPORTS%" >nul 2>&1
    if not errorlevel 1 (
        if exist "%~dp0.venv\Scripts\pythonw.exe" (
            start "" "%~dp0.venv\Scripts\pythonw.exe" "%STUDIO_SCRIPT%"
            exit /b 0
        )
        start "" "%~dp0.venv\Scripts\python.exe" "%STUDIO_SCRIPT%"
        exit /b 0
    )
)

where python >nul 2>&1
if %errorlevel%==0 (
    python -c "%CHECK_IMPORTS%" >nul 2>&1
    if not errorlevel 1 (
        where pythonw >nul 2>&1
        if %errorlevel%==0 (
            start "" pythonw "%STUDIO_SCRIPT%"
            exit /b 0
        )
        start "" python "%STUDIO_SCRIPT%"
        exit /b 0
    )
)

where py >nul 2>&1
if %errorlevel%==0 (
    py -3 -c "%CHECK_IMPORTS%" >nul 2>&1
    if not errorlevel 1 (
        start "" pyw -3 "%STUDIO_SCRIPT%"
        exit /b 0
    )
)

echo [ERROR] No Python environment with Studio packages (customtkinter, requests, google-auth-oauthlib, google-api-python-client, pillow) found.
echo Run setup_windows.bat or: pip install customtkinter pillow requests google-auth-oauthlib google-api-python-client
pause
exit /b 1
