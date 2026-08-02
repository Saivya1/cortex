import subprocess
from pathlib import Path
from cortex.tools.base import registry, ToolResult

@registry.register(
    name="execute_sandboxed_command",
    description="Run a shell command inside an isolated Docker sandbox container for maximum safety.",
    parameters={
        "type": "object",
        "properties": {
            "command": {"type": "string", "description": "Shell command to run inside container."},
            "image": {"type": "string", "description": "Docker container image (default 'python:3.11-slim')."}
        },
        "required": ["command"]
    },
    is_dangerous=True
)
def execute_sandboxed_command(command: str, image: str = "python:3.11-slim") -> ToolResult:
    try:
        # Check if docker is available
        check_docker = subprocess.run(["docker", "--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if check_docker.returncode != 0:
            return ToolResult(
                success=False,
                output="",
                error="Docker is not installed or running. Cannot run in containerized sandbox."
            )

        docker_cmd = [
            "docker", "run", "--rm",
            "-v", f"{Path.cwd()}:/workspace",
            "-w", "/workspace",
            image,
            "bash", "-c", command
        ]

        process = subprocess.run(docker_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=120)
        output = process.stdout
        if process.stderr:
            output += f"\n[STDERR]\n{process.stderr}"

        return ToolResult(success=(process.returncode == 0), output=output.strip())
    except subprocess.TimeoutExpired:
        return ToolResult(success=False, output="", error="Sandboxed execution timed out after 120 seconds.")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
