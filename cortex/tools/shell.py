import os
import subprocess
import platform
from cortex.tools.base import registry, ToolResult

@registry.register(
    name="execute_command",
    description="Run a shell/terminal command on the user's local operating system. Use with caution.",
    parameters={
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "The exact shell command line string to run."
            },
            "cwd": {
                "type": "string",
                "description": "Optional working directory path. Defaults to current directory."
            }
        },
        "required": ["command"]
    },
    is_dangerous=True
)
def execute_command(command: str, cwd: str = ".") -> ToolResult:
    try:
        current_os = platform.system()
        if current_os == "Windows":
            shell_cmd = ["powershell", "-NoProfile", "-Command", command]
        else:
            shell_cmd = ["/bin/bash", "-c", command]

        process = subprocess.run(
            shell_cmd,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=120
        )

        output = process.stdout
        if process.stderr:
            output += ("\n[STDERR]\n" + process.stderr)

        if process.returncode == 0:
            return ToolResult(success=True, output=output.strip() or "Command completed with no output.")
        else:
            return ToolResult(
                success=False,
                output=output.strip(),
                error=f"Command exited with status code {process.returncode}"
            )
    except subprocess.TimeoutExpired:
        return ToolResult(success=False, output="", error="Command execution timed out after 120 seconds.")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
