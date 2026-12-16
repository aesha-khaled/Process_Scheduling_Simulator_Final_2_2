@echo off
setlocal
cd /d "%~dp0"
py -c "import matplotlib" >nul 2>&1
if errorlevel 1 (
    echo Installing dependencies...
    py -m pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo Installation failed. Make sure Python and pip are installed.
        pause
        exit /b 1
    )
)
py main.py
if errorlevel 1 (
    echo.
    echo The application could not start. Check your Python installation.
    pause
    exit /b 1
)
