import os
import sys
import time
import platform
import threading
from typing import Optional, List, Dict, Any
from contextlib import contextmanager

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
from prompt_toolkit.formatted_text import HTML
from cortex.ui.audio import play_sound
from cortex.config import HISTORY_FILE

console = Console(record=True, highlight=False)

# ─── Ultra-Professional CLI Aesthetic System ───────────────────────────────

def print_banner(model: str = "DeepSeek-V4-Pro", provider: str = "custom", session_id: str = None):
    """Print high-end geometric logo banner and metadata card matching Claude Code & OpenCode."""
    cwd = os.getcwd()
    session_str = session_id or 'default'

    display_path = cwd
    if len(cwd) > 50:
        display_path = "..." + cwd[-47:]

    console.print()
    banner_logo = """[bold bright_cyan]
  ╭──────────────────────────────────────────────────────────────────────────╮
  │   ██████╗  ██████╗  ██████╗ ████████╗██████╗ ██╗  ██╗                  │
  │  ██╔════╝ ██╔═══██╗██╔══██╗╚══██╔══╝██╔════╝ ╚██╗██╔╝                  │
  │  ██║      ██║   ██║██████╔╝   ██║   █████╗    ╚███╔╝                   │
  │  ██║      ██║   ██║██╔══██╗   ██║   ██╔══╝    ██╔██╗                   │
  │  ╚██████╗ ╚██████╔╝██║  ██║   ██║   ███████╗ ██╔╝ ██╗                  │
  │   ╚═════╝  ╚═════╝ ╚═╝  ╚═╝   ╚═╝   ╚══════╝ ╚═╝  ╚═╝                  │
  │[dim]  Autonomous AI Terminal Agent Engine  ·  v0.2.0                      [/dim]│
  ╰──────────────────────────────────────────────────────────────────────────╯[/bold bright_cyan]"""

    console.print(banner_logo)
    console.print(
        f"  [bold cyan]model:[/bold cyan] [bold white]{model}[/bold white] [dim]({provider})[/dim]  [dim]·[/dim]  "
        f"[bold cyan]session:[/bold cyan] [white]{session_str}[/white]  [dim]·[/dim]  "
        f"[bold cyan]path:[/bold cyan] [dim]{display_path}[/dim]"
    )
    console.print(f"  [dim]type [/dim][bold yellow]/[/bold yellow][dim] for commands  ·  type [/dim][bold yellow]/help[/bold yellow][dim] for help menu  ·  press Ctrl+C to exit[/dim]")
    console.print(f"[dim]{'─' * 76}[/dim]\n")
    play_sound("success")

def print_user_msg(msg: str):
    """Clean minimalist user prompt rendering."""
    console.print(f"\n[bold bright_cyan]❯[/bold bright_cyan] [bold bright_white]{msg}[/bold bright_white]")

def print_agent_msg(msg: str):
    """
    Flowing markdown response rendering.
    Prints cleanly with Claude Code style bullet badge.
    """
    console.print("\n[bold bright_cyan]● Cortex[/bold bright_cyan]")
    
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
    Claude Code style tool execution badge:
    ⏺ Running execute_command (command="...")
    """
    play_sound("tool")
    
    args_list = []
    if args:
        for k, v in args.items():
            val_str = str(v)
            if len(val_str) > 55:
                val_str = val_str[:52] + "..."
            args_list.append(f'{k}="{val_str}"')
            
    args_str = ", ".join(args_list)
    danger_badge = " [bold red]!approval required[/bold red]" if is_dangerous else ""
    
    console.print(f"\n[bold cyan]⏺[/bold cyan] [bold white]{name}[/bold white] [dim]({args_str})[/dim]{danger_badge}")

def print_tool_result(success: bool, output: str, error: str = None):
    """
    Claude Code style tool result output with subtle elbow connector line.
    """
    if success:
        clean_out = output.strip() if output else "Done"
        lines = clean_out.splitlines()
        if len(lines) > 8:
            clean_out = "\n".join(lines[:8]) + f"\n... [+{len(lines)-8} lines truncated]"
            
        for i, line in enumerate(clean_out.splitlines()):
            prefix = "  └" if i == 0 else "   "
            console.print(f"{prefix} [dim]{line}[/dim]")
        play_sound("success")
    else:
        err_msg = error or output
        for i, line in enumerate(err_msg.splitlines()):
            prefix = "  └" if i == 0 else "   "
            console.print(f"{prefix} [red]{line}[/red]")
        play_sound("warning")

def print_meta_synthesis(tool_name: str, code: str):
    play_sound("meta")
    console.print(f"\n[bold magenta]⚡ Synthesized Tool:[/] [cyan]{tool_name}.py[/cyan]")
    for i, line in enumerate(code.splitlines()[:6]):
        prefix = "  └" if i == 0 else "   "
        console.print(f"{prefix} [dim]{line}[/dim]")

def confirm_execution(name: str, args: dict) -> bool:
    play_sound("warning")
    console.print(f"\n[bold yellow]⚠️ Action Confirmation:[/] Tool [bold white]{name}[/bold white]")
    for k, v in args.items():
        console.print(f"  [dim]•[/dim] [cyan]{k}:[/cyan] {v}")
    from rich.prompt import Confirm
    return Confirm.ask("[bold red]Allow execution?[/bold red]", default=False)

def print_error(msg: str):
    console.print(f"[bold red]Error:[/] {msg}")

def print_success(msg: str):
    console.print(f"[bold green]✓[/bold green] {msg}")

def export_session(fmt: str) -> str:
    export_dir = os.path.expanduser("~/.cortex/exports")
    os.makedirs(export_dir, exist_ok=True)
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    file_name = f"session_{timestamp}.{fmt}"
    file_path = os.path.join(export_dir, file_name)
    
    from rich.terminal_theme import MONOKAI
    if fmt == "svg":
        console.save_svg(file_path, title="Cortex Session", theme=MONOKAI)
    else:
        console.save_html(file_path, theme=MONOKAI)
    return file_path

def get_input_prompt(session_id: str = "default", completer=None) -> PromptSession:
    """Return PromptSession with HTML formatted cyan prompt symbol and slash command completer."""
    history_file = os.path.join(os.path.dirname(HISTORY_FILE), f"history_{session_id}.txt")
    kwargs = {
        "history": FileHistory(history_file),
        "auto_suggest": AutoSuggestFromHistory(),
        "message": HTML("<cyan><b>❯ </b></cyan>"),
    }
    if completer:
        kwargs["completer"] = completer
        kwargs["complete_while_typing"] = True
    return PromptSession(**kwargs)

@contextmanager
def thinking_spinner(msg: str = "Cortex is thinking..."):
    """Animated status spinner during LLM thinking and reasoning."""
    with console.status(f"[bold cyan]⠋[/bold cyan] [dim]{msg}[/dim]", spinner="dots", spinner_style="cyan"):
        yield

def print_help_menu():
    """Categorized, sleek help menu matching Claude Code & Hermes CLI."""
    table = Table(
        title="⚡ Cortex Commands & Shortcuts",
        border_style="dim",
        box=box.SIMPLE_HEAD,
        header_style="bold cyan",
        show_edge=False
    )
    table.add_column("Category", style="dim", width=20)
    table.add_column("Command", style="bold yellow", width=22)
    table.add_column("Description", style="white")

    table.add_row("⚡ Workflows", "/audit <path>", "Security, bug, and quality audit")
    table.add_row("", "/fix <issue>", "Diagnose, patch & re-test code")
    table.add_row("", "/plan <goal>", "Technical architecture implementation plan")
    table.add_row("", "/architect <app>", "Build full-stack app & launch dev server")
    table.add_row("", "/shadow <cmd>", "Monitor execution & auto-heal errors")

    table.add_row("🤖 Agent Matrix", "/swarm <task>", "Deploy 100 parallel sub-agent matrix")
    table.add_row("", "/worktree <cmd>", "Git worktree isolation manager")
    table.add_row("", "/agent [status]", "Agent Manager status & control")
    table.add_row("", "/auth [add|rotate]", "Multi-Auth key rotator & failover")
    table.add_row("", "/sandbox <cmd>", "Isolated Docker container execution")

    table.add_row("🔌 Integrations", "/symbols <path>", "Parse AST symbols & file structure")
    table.add_row("", "/mcp <cmd>", "Model Context Protocol (MCP) server manager")
    table.add_row("", "/meta <tool>", "Synthesize custom Python tool dynamically")
    table.add_row("", "/skills", "Manage persistent reusable Markdown skills")

    table.add_row("🧠 Memory & Core", "/fts <query>", "High-speed SQLite FTS5 full-text search")
    table.add_row("", "/consolidate", "Consolidate facts into vector memory")
    table.add_row("", "/dashboard", "Launch web dashboard (FastAPI + HTMX)")
    table.add_row("", "/vision <img>", "Multi-modal image analysis with vision LLM")
    table.add_row("", "/export [fmt]", "Export session as dark-themed HTML or SVG")
    table.add_row("", "/tools", "Display active Tool Registry")
    table.add_row("", "/clear", "Clear terminal screen")

    console.print()
    console.print(table)
    console.print()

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

def print_worktree_table(sessions: List[Any]):
    table = Table(title="🌱 Active Git Worktrees", border_style="cyan", box=box.ROUNDED)
    table.add_column("ID", style="dim")
    table.add_column("Name", style="bold white")
    table.add_column("Branch", style="cyan")
    table.add_column("State", style="bold green")
    table.add_column("Path", style="dim")
    for s in sessions:
        table.add_row(
            getattr(s, 'id', ''),
            getattr(s, 'name', ''),
            getattr(s, 'branch', ''),
            getattr(s, 'state', ''),
            getattr(s, 'path', '')
        )
    console.print(table)

def print_swarm_activation(task: str):
    console.print(f"\n[bold magenta]🐝 Swarm Matrix Activated:[/] {task}")

def print_architect_activation(app_spec: str):
    console.print(f"\n[bold cyan]🏗️ Architect Engine Activated:[/] {app_spec}")

def print_shadow_activation(cmd: str):
    console.print(f"\n[bold magenta]👻 Shadow Engine Active:[/] {cmd}")

class StatusBar:
    def __init__(self):
        pass
    def start(self):
        pass
    def stop(self):
        pass
    def update(self, **kwargs):
        pass
    def set_status(self, status: str):
        pass

status_bar = StatusBar()
