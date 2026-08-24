@echo off
set "PYTHONDONTWRITEBYTECODE=1"
set "GRAPH_MAKER_PYTHON=%~dp0.venv\Scripts\pythonw.exe"

if not exist "%GRAPH_MAKER_PYTHON%" (
    echo Graph Maker is not set up yet.
    echo Run setup.bat first.
    pause
    exit /b 1
)

if "%~1"=="" (
    start "" "%GRAPH_MAKER_PYTHON%" "%~dp0Graph_maker.py"
) else (
    start "" "%GRAPH_MAKER_PYTHON%" "%~dp0Graph_maker.py" "%~f1"
)
