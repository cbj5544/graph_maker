@echo off
setlocal
cd /d "%~dp0"

set "BUILD_PYTHON=%~dp0.venv\Scripts\python.exe"
set "ISCC=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"

if not exist "%BUILD_PYTHON%" (
    echo Graph Maker is not set up yet. Run setup.bat first.
    pause
    exit /b 1
)
if not exist "%ISCC%" (
    echo Inno Setup 6 is required to build the installer.
    echo Install it with: winget install JRSoftware.InnoSetup
    pause
    exit /b 1
)

echo Building Graph Maker application files...
"%BUILD_PYTHON%" -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --windowed ^
    --onedir ^
    --distpath "%~dp0dist_installer" ^
    --workpath "%~dp0build_installer" ^
    --icon "%~dp0assets\GraphMaker.ico" ^
    --name "Graph Maker Beta 0.1.0" ^
    "%~dp0Graph_maker.py"
if errorlevel 1 goto build_failed

echo Building installer...
"%ISCC%" "%~dp0installer.iss"
if errorlevel 1 goto build_failed

echo.
echo Installer build complete:
echo %~dp0dist\Graph Maker Beta 0.1.0 Setup.exe
pause
exit /b 0

:build_failed
echo.
echo Installer build failed. Check the messages above.
pause
exit /b 1
