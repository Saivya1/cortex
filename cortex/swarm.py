import concurrent.futures
from typing import Dict, Any, List
from rich.panel import Panel
from rich.columns import Columns
from cortex.config import CortexConfig
from cortex.agent import CortexAgent
from cortex.ui.display import console, play_sound

SWARM_ROLES = {
    "Architect": "You are the Architect Agent. Your job is to analyze the user requirement and generate a step-by-step technical plan.",
    "Coder": "You are the Coder Agent. Your job is to write clean, modular code to solve the requirement.",
    "Auditor": "You are the Security Auditor Agent. Your job is to audit code for bugs, edge cases, and security vulnerabilities.",
    "Tester": "You are the Tester Agent. Your job is to verify code execution and test outputs."
}

class SwarmOrchestrator:
    def __init__(self, config: CortexConfig, auto_approve: bool = False):
        self.config = config
        self.auto_approve = auto_approve

    def run_swarm(self, prompt: str) -> str:
        console.print(Panel(
            f"[bold magenta]🐝 Sub-Cortex Swarm Activated[/bold magenta]\n"
            f"[bold white]Task:[/] {prompt}\n"
            f"[dim]Spawning 4 Parallel Sub-Agents: Architect, Coder, Auditor, Tester...[/dim]",
            border_style="magenta"
        ))
        play_sound("meta")

        results: Dict[str, str] = {}

        # Step 1: Architect plans
        console.print("\n[bold cyan]1. Architect Agent planning solution...[/bold cyan]")
        architect = CortexAgent(self.config, auto_approve=self.auto_approve)
        plan = architect.run_query(
            f"Role: Architect. Analyze this task and produce a concise 3-step execution plan: {prompt}"
        )
        results["Architect"] = plan

        # Step 2: Parallel execution (Coder & Auditor)
        console.print("\n[bold cyan]2. Spawning Coder & Auditor Agents in parallel...[/bold cyan]")
        
        def run_coder():
            coder = CortexAgent(self.config, auto_approve=self.auto_approve)
            return coder.run_query(f"Role: Coder. Execute code creation based on this plan:\n{plan}")

        def run_auditor():
            auditor = CortexAgent(self.config, auto_approve=self.auto_approve)
            return auditor.run_query(f"Role: Auditor. Audit potential security or logic issues for this task: {prompt}")

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            coder_future = executor.submit(run_coder)
            auditor_future = executor.submit(run_auditor)

            results["Coder"] = coder_future.result()
            results["Auditor"] = auditor_future.result()

        # Step 3: Display Swarm Panel Dashboard
        panels = [
            Panel(results["Architect"], title="[bold cyan]🏛️ Architect[/bold cyan]", border_style="cyan", width=40),
            Panel(results["Coder"], title="[bold green]💻 Coder[/bold green]", border_style="green", width=40),
            Panel(results["Auditor"], title="[bold yellow]🛡️ Auditor[/bold yellow]", border_style="yellow", width=40)
        ]
        console.print(Columns(panels))

        # Step 4: Tester final synthesis
        console.print("\n[bold cyan]3. Tester Agent verifying final result...[/bold cyan]")
        tester = CortexAgent(self.config, auto_approve=self.auto_approve)
        final_summary = tester.run_query(
            f"Role: Tester. Synthesize final results and verify completion of task: '{prompt}'."
        )

        play_sound("success")
        return final_summary
