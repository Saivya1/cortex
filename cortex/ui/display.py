import os
import sys
import time
import platform
import threading
from typing import Optional, List, Dict, Any

# Ensure UTF-8 output on Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

from rich.console import Console, Group
from rich.markdown import Markdown
from rich.panel import Panel
from rich.live import Live
from rich.table import Table
from rich.columns import Columns
from rich.text import Text
from rich.syntax import Syntax
from rich.style import Style
from rich import box
from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
from cortex.ui.audio import play_sound
from cortex.config import HISTORY_FILE

console = Console(highlight=False)

# ─── Professional CLI Aesthetic System ──────────────────────────────────────

def print_banner(model: str = "DeepSeek-V4-Pro", provider: str = "custom", session_id: str = None):
    """Print ultra-sleek, professional header bar with Cortex branding."""
    cwd = os.getcwd()
    session_str = session_id or 'default'

    # Truncate long paths
    display_path = cwd
    if len(cwd) > 50:
        display_path = "..." + cwd[-47:]

    console.print()

    # Top border line
    width = max(70, len(cwd) + 10)
    console.print(f"[dim]{'─' * width}[/dim]")

    # Brand line
    console.print(f"  [bold bright_cyan]⬡[/bold bright_cyan] [bold bright_cyan]CORTEX[/bold bright_cyan] [dim]│[/dim] [bold white]{model}[/bold white] [dim]│[/dim] [dim]{provider}[/dim]")

    # Info line
    console.print(f"  [dim]session:[/dim] [cyan]{session_str}[/cyan] [dim]│[/dim] [dim]{display_path}[/dim]")

    # Bottom border line
    console.print(f"[dim]{'─' * width}[/dim]")

    console.print(f"\n[dim]  [bold yellow]/[/bold yellow] commands  ·  [bold white]exit[/bold white] to quit[/dim]\n")
    play_sound("success")

def print_user_msg(msg: str):
    """Clean minimalist user prompt rendering."""
    console.print(f"\n[bold bright_cyan]❯[/bold bright_cyan] [bright_white]{msg}[/bright_white]")

def print_agent_msg(msg: str):
    """
    Flowing markdown response rendering.
    Prints cleanly with Cortex header badge.
    """
    console.print("\n[bold bright_cyan]⬡ Cortex[/bold bright_cyan]")
    
    if "```" in msg:
        parts = msg.split("```")
        for i, part in enumerate(parts):
            if i % 2 == 1:  # Code block
                lines = part.split("\n", 1)
                lang = lines[0].strip() if lines else "text"
                code = lines[1] if len(lines) > 1 else ""
                try:
                    syntax = Syntax(code, lang or "text", theme="monokai", padding=(1, 2))
                    console.print(syntax)
                except Exception:
                    console.print(Panel(code, border_style="dim", box=box.ROUNDED))
            else:
                if part.strip():
                    console.print(Markdown(part))
    else:
        console.print(Markdown(msg))
        
    console.print()
    play_sound("success")

def print_tool_call(name: str, args: dict, is_dangerous: bool):
    """
    Compact tool execution badge:
    ⏺ execute_command(command="...")
    """
    play_sound("tool")
    
    args_list = []
    if args:
        for k, v in args.items():
            val_str = str(v)
            if len(val_str) > 60:
                val_str = val_str[:57] + "..."
            args_list.append(f'{k}="{val_str}"')
            
    args_str = ", ".join(args_list)
    danger_badge = " [bold red]!approval required[/bold red]" if is_dangerous else ""
    
    console.print(f"\n[bold cyan]⏺[/bold cyan] [bold white]{name}[/bold white][dim]({args_str})[/dim]{danger_badge}")

def print_tool_result(success: bool, output: str, error: str = None):
    """
    Compact tool result output with subtle left border line.
    """
    if success:
        clean_out = output.strip() if output else "Done"
        lines = clean_out.splitlines()
        if len(lines) > 8:
            clean_out = "\n".join(lines[:8]) + f"\n... [+{len(lines)-8} lines]"
            
        for line in clean_out.splitlines():
            console.print(f"  [dim]╵[/dim] [dim]{line}[/dim]")
        play_sound("success")
    else:
        err_msg = error or output
        for line in err_msg.splitlines():
            console.print(f"  [dim]╵[/dim] [red]{line}[/red]")
        play_sound("warning")

def print_meta_synthesis(tool_name: str, code: str):
    play_sound("meta")
    console.print(f"\n[bold magenta]⚡ Synthesized tool:[/bold magenta] [cyan]{tool_name}.py[/cyan]")
    for line in code.splitlines()[:6]:
        console.print(f"  [dim]╵[/dim] [dim]{line}[/dim]")

def confirm_execution(name: str, args: dict) -> bool:
    play_sound("warning")
    console.print(f"\n[bold yellow]⚠️ Action Confirmation:[/] Tool [bold white]{name}[/bold white]")
    for k, v in args.items():
        console.print(f"  [dim]•[/dim] [cyan]{k}:[/cyan] {v}")
    return Confirm.ask("[bold red]Allow execution?[/bold red]", default=False)

def print_error(msg: str):
    console.print(f"[bold red]Error:[/] {msg}")

def print_success(msg: str):
    console.print(f"[bold green]✓[/bold green] {msg}")

def get_input_prompt(session_id: str = "default") -> PromptSession:
    history_file = os.path.join(os.path.dirname(HISTORY_FILE), f"history_{session_id}.txt")
    return PromptSession(
        history=FileHistory(history_file),
        auto_suggest=AutoSuggestFromHistory(),
        message=[
            ("class:prompt", "[bold bright_cyan]❯ [/bold bright_cyan]"),
        ],
    )

def print_help_menu():
    console.print("\n[bold cyan]Cortex Commands & Shortcuts:[/bold cyan]")
    console.print("  [bold yellow]/skills[/bold yellow]          • Manage persistent Markdown skills")
    console.print("  [bold yellow]/gateway[/bold yellow]         • Omni-Channel HTTP/Telegram/Discord gateway")
    console.print("  [bold yellow]/fts[/bold yellow]             • High-speed SQLite FTS5 memory search")
    console.print("  [bold yellow]/audit <path>[/bold yellow]    • Audit code for security & bugs")
    console.print("  [bold yellow]/fix <issue>[/bold yellow]     • Diagnose, patch & re-test code")
    console.print("  [bold yellow]/plan <goal>[/bold yellow]     • Generate technical architecture plan")
    console.print("  [bold yellow]/swarm <task>[/bold yellow]    • Deploy 100 parallel sub-agent workers")
    console.print("  [bold yellow]/architect <app>[/bold yellow] • Build full-stack app & launch dev server")
    console.print("  [bold yellow]/shadow <cmd>[/bold yellow]   • Monitor command execution & auto-heal errors")
    console.print("  [bold yellow]/meta <tool>[/bold yellow]     • Synthesize custom python tool dynamically")
    console.print("  [bold yellow]/mcp <cmd> <...>[/bold yellow]  • Manage MCP servers (list, add, start, stop, remove)")
    console.print("  [bold yellow]/symbols <path> [sym][/bold yellow]  • AST symbol search & file structure analysis")
    console.print("  [bold yellow]/consolidate [sid][/bold yellow] • Auto memory consolidation & fact extraction")
    console.print("  [bold yellow]/sandbox <cmd> [img][/bold yellow] • Isolated Docker sandbox execution")
    console.print("  [bold yellow]/worktree <cmd> <...>[/bold yellow] • Agent worktree isolation (create/list/remove/merge)")
    console.print("  [bold yellow]/agent [status][/bold yellow] • Agent Manager status & control")
    console.print("  [bold yellow]/dashboard [start][/bold yellow] • Web dashboard (FastAPI + HTMX)")
    console.print("  [bold yellow]/vision <img> [prompt][/bold yellow] • Multi-modal image analysis with vision LLM")
    console.print("  [bold yellow]/tools[/bold yellow]           • Display active Tool Registry")
    console.print("  [bold yellow]/clear[/bold yellow]           • Clear terminal screen")
    console.print("  [bold yellow]/help[/bold yellow]            • Display command menu\n")

def print_tools_table(tools_list):
    table = Table(title="🔧 Cortex Tool Registry", border_style="cyan", box=box.ROUNDED)
    table.add_column("Tool Name", style="bold white")
    table.add_column("Dangerous", style="bold red", justify="center")
    table.add_column("Description", style="dim")
    for t in tools_list:
        table.add_row(t.name if hasattr(t, 'name') else t.get('name'), "YES" if getattr(t, 'is_dangerous', False) else "No", t.description if hasattr(t, 'description') else t.get('description'))
    console.print(table)

def print_memories(memories: List[Dict[str, Any]]):
    if not memories:
        console.print("[dim]No memories stored yet.[/dim]")
        return
    table = Table(title="Cortex Memories", border_style="cyan", box=box.ROUNDED)
    table.add_column("ID", style="dim")
    table.add_column("Role", style="bold cyan")
    table.add_column("Content", style="bright_white")
    for m in memories:
        table.add_row(str(m.get("id", "")), m.get("role", ""), m.get("content", ""))
    console.print(table)

def print_token_stats(stats: Dict[str, Any]):
    table = Table(title="Token & Usage Statistics", border_style="cyan", box=box.ROUNDED)
    table.add_column("Metric", style="bold white")
    table.add_column("Value", style="cyan")
    for k, v in stats.items():
        table.add_row(str(k), str(v))
    console.print(table)

def print_sessions(sessions: List[str], current: str):
    table = Table(title="Sessions", border_style="cyan", box=box.ROUNDED)
    table.add_column("Session ID", style="bold white")
    table.add_column("Status", style="green")
    for s in sessions:
        status = "Active" if s == current else ""
        table.add_row(s, status)
    console.print(table)

def print_mcp_servers(servers: List[Dict[str, Any]]):
    table = Table(title="MCP Servers", border_style="cyan", box=box.ROUNDED)
    table.add_column("Server Name", style="bold white")
    table.add_column("Status", style="green")
    for s in servers:
        table.add_row(s.get("name", ""), s.get("status", "connected"))
    console.print(table)

def print_swarm_activation(task: str):
    console.print(f"\n[bold magenta]🐝 Swarm Matrix Activated:[/bold magenta] {task}")

def print_architect_activation(app_spec: str):
    console.print(f"\n[bold cyan]🏗️ Architect Engine Activated:[/bold cyan] {app_spec}")

def print_shadow_activation(cmd: str):
    console.print(f"\n[bold magenta]👻 Shadow Engine Active:[/bold magenta] {cmd}")

# Status Bar class
class StatusBar:
    def __init__(self):
        self.model = ""
        self.session = ""
        self.status = ""
        self.tokens_in = 0
        self.tokens_out = 0
        self.cost = 0.0

    def start(self):
        pass

    def stop(self):
        pass

    def update(self, model: str = None, session: str = None, tokens_in: int = None,
               tokens_out: int = None, cost: float = None):
        if model is not None:
            self.model = model
        if session is not None:
            self.session = session
        if tokens_in is not None:
            self.tokens_in = tokens_in
        if tokens_out is not None:
            self.tokens_out = tokens_out
        if cost is not None:
            self.cost = cost

    def set_status(self, status: str):
        self.status = status

    def render(self) -> str:
        status_colors = {
            "ready": "green",
            "thinking": "yellow",
            "tool": "cyan",
            "done": "green",
            "error": "red",
        }
        status_icons = {
            "ready": "●",
            "thinking": "◌",
            "tool": "⏺",
            "done": "✓",
            "error": "✗",
        }
        status = self.status or "ready"
        color = status_colors.get(status, "green")
        icon = status_icons.get(status, "●")
        parts = [f"[bold {color}]{icon} {status}[/bold {color}]"]
        if self.tokens_in or self.tokens_out:
            parts.append(f"[dim]in:{self.tokens_in} out:{self.tokens_out}[/dim]")
        if self.cost:
            parts.append(f"[dim]${self.cost:.4f}[/dim]")
        return f"[dim]{' │ '.join(parts)}[/dim]"


status_bar = StatusBar()
