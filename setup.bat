@echo off
setlocal
cd /d "%~dp0"

set "VENV_PYTHON=%~dp0.venv\Scripts\python.exe"

if exist "%VENV_PYTHON%" goto install_packages

where py >nul 2>nul
if not errorlevel 1 (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
    if not errorlevel 1 (
        echo Creating the Graph Maker environment...
        py -3 -m venv "%~dp0.venv"
        if errorlevel 1 goto setup_failed
        goto install_packages
    )
)

for /d %%D in ("%LocalAppData%\Programs\Python\Python3*") do (
    if exist "%%~fD\python.exe" (
        "%%~fD\python.exe" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
        if not errorlevel 1 (
            set "PYTHON_EXE=%%~fD\python.exe"
            goto create_with_exe
        )
    )
)

where python >nul 2>nul
if not errorlevel 1 (
    python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
    if not errorlevel 1 (
        echo Creating the Graph Maker environment...
        python -m venv "%~dp0.venv"
        if errorlevel 1 goto setup_failed
        goto install_packages
    )
)

echo Python 3.11 or newer was not found.
echo Install Python from https://www.python.org/downloads/
echo During installation, enable "Add python.exe to PATH", then run setup.bat again.
pause
exit /b 1

:create_with_exe
echo Creating the Graph Maker environment...
"%PYTHON_EXE%" -m venv "%~dp0.venv"
if errorlevel 1 goto setup_failed
goto install_packages

:install_packages
echo Installing Graph Maker requirements...
"%VENV_PYTHON%" -m pip install --upgrade pip
if errorlevel 1 goto setup_failed
"%VENV_PYTHON%" -m pip install -r "%~dp0requirements.txt"
if errorlevel 1 goto setup_failed

echo.
echo Graph Maker setup is complete.
echo You can now run run_graph_maker.bat.
pause
exit /b 0

:setup_failed
echo.
echo Setup failed. Check the messages above and try again.
pause
exit /b 1
