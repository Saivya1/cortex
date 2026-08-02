@echo off
REM Cortex CLI Launcher
REM Autonomous AI Terminal Engine

set "CORTEX_DIR=D:\temp\cortex"

REM Add cortex to PYTHONPATH
set "PYTHONPATH=%CORTEX_DIR%;%PYTHONPATH%"

REM Run cortex CLI
python -m cortex.cli %*
