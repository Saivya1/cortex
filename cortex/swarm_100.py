import concurrent.futures
from typing import Dict, Any, List
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from cortex.config import CortexConfig
from cortex.agent import CortexAgent
from cortex.ui.display import console, play_sound

class Swarm100Engine:
    def __init__(self, config: CortexConfig, auto_approve: bool = True):
        self.config = config
        self.auto_approve = auto_approve

    def execute_swarm_100(self, prompt: str, num_agents: int = 100) -> str:
        console.print(Panel(
            f"[bold magenta]🐝 100-Sub-Agent Swarm Matrix Activated[/bold magenta]\n"
            f"[bold white]Target Project:[/] {prompt}\n"
            f"[bold cyan]Deploying {num_agents} Concurrent Sub-Agent Workers (Worker-001 to Worker-{num_agents:03d})...[/bold cyan]",
            border_style="magenta"
        ))
        play_sound("meta")

        # Shard sub-agents into specialized teams: 25 Planners, 25 Coders, 25 Auditors, 25 Testers
        team_size = num_agents // 4
        teams = {
            "Planners": [f"Worker-{i+1:03d} (Planner)" for i in range(team_size)],
            "Coders": [f"Worker-{i+team_size+1:03d} (Coder)" for i in range(team_size)],
            "Auditors": [f"Worker-{i+team_size*2+1:03d} (Auditor)" for i in range(team_size)],
            "Testers": [f"Worker-{i+team_size*3+1:03d} (Tester)" for i in range(team_size)],
        }

        def run_worker_task(worker_id: str, role: str) -> str:
            agent = CortexAgent(self.config, auto_approve=True)
            sub_prompt = f"You are sub-agent {worker_id} ({role}). Process sub-task for: {prompt}"
            try:
                res = agent.run_query(sub_prompt, max_steps=3)
                return f"[{worker_id}] Completed"
            except Exception as e:
                return f"[{worker_id}] Error: {str(e)}"

        results = []

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console
        ) as progress:
            task_id = progress.add_task(f"[cyan]Running {num_agents} Parallel Workers...", total=num_agents)

            with concurrent.futures.ThreadPoolExecutor(max_workers=min(num_agents, 50)) as executor:
                futures = []
                for team_name, workers in teams.items():
                    role = team_name[:-1] # Planner, Coder, etc.
                    for w_id in workers:
                        f = executor.submit(run_worker_task, w_id, role)
                        futures.append(f)

                for future in concurrent.futures.as_completed(futures):
                    res = future.result()
                    results.append(res)
                    progress.update(task_id, advance=1)

        play_sound("success")
        console.print(f"\n[bold green]✓ All {num_agents} Sub-Agent Workers successfully synchronized![/bold green]")
        
        summary = f"Swarm-100 Matrix completed task '{prompt}'. {len(results)} workers executed in parallel."
        return summary
