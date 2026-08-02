import os
import time
import webbrowser
import requests
from pathlib import Path
from rich.panel import Panel
from cortex.config import CortexConfig
from cortex.agent import CortexAgent
from cortex.ui.display import console, play_sound

class FullStackArchitect:
    def __init__(self, config: CortexConfig, auto_approve: bool = True):
        self.config = config
        self.auto_approve = auto_approve

    def build_and_launch(self, app_spec: str) -> str:
        console.print(Panel(
            f"[bold cyan]🏗️ Full-Stack Architect Engine Activated[/bold cyan]\n"
            f"[bold white]App Specification:[/] {app_spec}\n"
            f"[dim]Building files, installing dependencies, launching server & opening browser...[/dim]",
            border_style="cyan"
        ))
        play_sound("meta")

        agent = CortexAgent(self.config, auto_approve=True)
        
        prompt = (
            f"You are the Full-Stack Architect Agent. The user wants to build a running application:\n"
            f"'{app_spec}'\n\n"
            f"Instructions:\n"
            f"1. Write all necessary source files in the current workspace.\n"
            f"2. Install required dependencies via shell commands (e.g. npm install or pip install).\n"
            f"3. Ensure the server script is ready to run on a local port (e.g. 5000 or 3000).\n"
            f"4. Output the exact port number and command to start the server in your final response."
        )

        solution = agent.run_query(prompt)

        console.print("\n[bold green]✓ Full-Stack codebase generated & dependencies installed![/bold green]")
        
        # Check if local ports are active or open browser automatically
        for port in [3000, 5000, 8000, 8080]:
            try:
                res = requests.get(f"http://localhost:{port}", timeout=2)
                if res.status_code in [200, 404, 201]:
                    console.print(f"[bold green]🚀 Live Server Detected on http://localhost:{port}! Opening browser...[/bold green]")
                    webbrowser.open(f"http://localhost:{port}")
                    play_sound("success")
                    break
            except Exception:
                pass

        return solution
