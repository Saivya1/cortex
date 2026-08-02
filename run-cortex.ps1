# Cortex CLI Launcher (PowerShell)
$CORTEX_DIR = "D:\temp\cortex"
$env:PYTHONPATH = "$CORTEX_DIR;$env:PYTHONPATH"

& python "$CORTEX_DIR\cortex\cli.py" $args
