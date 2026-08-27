@echo off
setlocal
cd /d "%~dp0"

set "BUILD_PYTHON=%~dp0.venv\Scripts\python.exe"

if not exist "%BUILD_PYTHON%" (
    echo Graph Maker is not set up yet.
    echo Run setup.bat first.
    pause
    exit /b 1
)

echo Installing the packaging tool...
"%BUILD_PYTHON%" -m pip install pyinstaller
if errorlevel 1 goto build_failed

echo Building the portable Graph Maker application...
"%BUILD_PYTHON%" -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --windowed ^
    --onedir ^
    --icon "%~dp0assets\GraphMaker.ico" ^
    --name "Graph Maker Beta 0.1.0" ^
    "%~dp0Graph_maker.py"
if errorlevel 1 goto build_failed

echo.
echo Portable build complete:
echo %~dp0dist\Graph Maker Beta 0.1.0\Graph Maker Beta 0.1.0.exe
pause
exit /b 0

:build_failed
echo.
echo Portable build failed. Check the messages above.
pause
exit /b 1
