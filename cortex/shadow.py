import os
import subprocess
import platform
from rich.panel import Panel
from cortex.config import CortexConfig
from cortex.agent import CortexAgent
from cortex.workspace import workspace_mgr
from cortex.ui.display import console, play_sound

class ShadowEngine:
    def __init__(self, config: CortexConfig, auto_approve: bool = False):
        self.config = config
        self.auto_approve = auto_approve

    def watch_and_heal(self, command: str) -> str:
        """
        Executes command, intercepts failures, and automatically heals broken code in-place.
        """
        console.print(Panel(
            f"[bold magenta]👻 Cortex Shadow Agent Active[/bold magenta]\n"
            f"[bold white]Monitoring Command:[/] {command}\n"
            f"[dim]Auto-intercepting errors & applying 1-click code fixes...[/dim]",
            border_style="magenta"
        ))
        play_sound("meta")

        # 1. Take workspace snapshot before running command
        workspace_mgr.create_snapshot("shadow_pre")

        # 2. Run command
        current_os = platform.system()
        if current_os == "Windows":
            shell_cmd = ["powershell", "-NoProfile", "-Command", command]
        else:
            shell_cmd = ["/bin/bash", "-c", command]

        process = subprocess.run(
            shell_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )

        output = process.stdout
        error_trace = process.stderr

        if process.returncode == 0:
            console.print("[bold green]✓ Command completed clean with 0 exit code![/bold green]")
            console.print(output)
            play_sound("success")
            return output

        # 3. Command Failed - Intercept error & auto-heal!
        play_sound("warning")
        full_error_log = (output + "\n" + error_trace).strip()
        
        console.print(Panel(
            f"[bold red]❌ Command Error Intercepted (Exit Code {process.returncode})[/bold red]\n\n"
            f"[dim]{full_error_log[:500]}...\n[Truncated log][/dim]",
            title="[bold red]Shadow Interceptor[/bold red]",
            border_style="red"
        ))

        console.print("\n[bold cyan]⚡ Shadow Engine diagnosing & applying code fix directly into workspace...[/bold cyan]")
        
        agent = CortexAgent(self.config, auto_approve=True)
        heal_prompt = (
            f"The following command failed on the user's system:\n`{command}`\n\n"
            f"Error Output:\n```\n{full_error_log}\n```\n\n"
            f"Diagnose the root cause, inspect the codebase files, and apply the exact fix directly to the files using tools."
        )
        
        solution = agent.run_query(heal_prompt)

        console.print("[bold green]✓ Shadow Agent applied code fix directly into workspace! Re-testing...[/bold green]")
        
        # 4. Re-verify command after fix
        retest_proc = subprocess.run(shell_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if retest_proc.returncode == 0:
            console.print("[bold green]🎉 SUCCESS! Auto-Healing verified! Command is now running clean.[/bold green]")
            play_sound("success")
        else:
            console.print(f"[bold yellow]⚠️ Fix applied, but re-test exited with status {retest_proc.returncode}. Review changes or run 'cortex rollback'.[/bold yellow]")

        return solution
