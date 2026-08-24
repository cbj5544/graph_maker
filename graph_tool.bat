@echo off
set "PYTHONDONTWRITEBYTECODE=1"
set "GRAPH_MAKER_PYTHON=C:\Users\korea1\anaconda3\envs\graph_tool\pythonw.exe"

if not exist "%GRAPH_MAKER_PYTHON%" (
    echo Graph Maker Python environment was not found:
    echo %GRAPH_MAKER_PYTHON%
    pause
    exit /b 1
)

if "%~1"=="" (
    start "" "%GRAPH_MAKER_PYTHON%" "%~dp0Graph_maker.py"
) else (
    start "" "%GRAPH_MAKER_PYTHON%" "%~dp0Graph_maker.py" "%~f1"
)
