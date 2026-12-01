@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "APP_EXE=%~dp0app\StreamClipBot.exe"
set "FLUTTER_EXE_A=%~dp0desktop_app\build\windows\x64\runner\Release\StreamClipBot.exe"
set "FLUTTER_EXE_B=%~dp0desktop_app\build\windows\x64\runner\Release\bot_automation_windows.exe"

if exist "%APP_EXE%" (
    start "" /D "%~dp0app" "%APP_EXE%"
    exit /b 0
)

if exist "%FLUTTER_EXE_A%" (
    start "" /D "%~dp0desktop_app\build\windows\x64\runner\Release" "%FLUTTER_EXE_A%"
    exit /b 0
)

if exist "%FLUTTER_EXE_B%" (
    start "" /D "%~dp0desktop_app\build\windows\x64\runner\Release" "%FLUTTER_EXE_B%"
    exit /b 0
)

echo ============================================================
echo   StreamClipBot Windows Desktop Executable Not Found
echo ============================================================
echo Expected location: "%APP_EXE%"
echo.
echo Options:
echo   1. Download the prebuilt Windows release and place it in app\
echo   2. Or build the Flutter Windows app from desktop_app\:
echo        cd desktop_app ^&^& flutter build windows --release
echo   3. Or launch Kaggle Cloud & OAuth Studio right now:
echo        open_kaggle_studio.bat
echo ============================================================
pause
exit /b 1
