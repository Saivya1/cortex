import os
import sys
import time
import platform
import threading
import difflib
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

console = Console(record=True)

# ─── Professional Minimalist Aesthetic System ──────────────────────────────

def print_banner(model: str = "DeepSeek-V4-Pro", provider: str = "custom", session_id: str = None):
    """Print ultra-sleek, professional header bar with Cortex branding."""
    cwd = os.getcwd()
    session_str = session_id or 'default'
    
    header_content = (
        f"[bold bright_cyan]cortex[/bold bright_cyan] [dim]•[/dim] "
        f"[bold white]{model}[/bold white] [dim]({provider})[/dim] [dim]•[/dim] "
        f"[dim]session:[/dim] [cyan]{session_str}[/cyan] [dim]•[/dim] "
        f"[dim]{cwd}[/dim]"
    )

    console.print()
    console.print(Panel(
        header_content,
        border_style="cyan",
        box=box.ROUNDED,
        expand=False,
        padding=(0, 2)
    ))
    console.print("[dim]Type [bold yellow]'/'[/bold yellow] for commands, [bold yellow]'exit'[/bold yellow] to quit.[/dim]\n")
    play_sound("success")

def print_user_msg(msg: str):
    """Clean minimalist user prompt rendering."""
    console.print(f"\n[bold bright_cyan]>[/bold bright_cyan] [bright_white]{msg}[/bright_white]")

def print_agent_msg(msg: str):
    """
    Flowing markdown response rendering.
    Prints cleanly with Cortex header badge.
    """
    console.print("\n[bold cyan]● Cortex[/bold cyan]")
    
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

def search_history(query: str = "", limit: int = 20) -> List[Dict[str, Any]]:
    """Fuzzy-filter entries from history_default.txt."""
    path = os.path.join(os.path.dirname(HISTORY_FILE), "history_default.txt")
    history = FileHistory(path).load_history_strings()
    entries = list(history)
    if not query:
        return [
            {"line": i, "content": e}
            for i, e in enumerate(entries[:limit], start=1)
        ]
    scored = []
    for i, e in enumerate(entries, start=1):
        ratio = difflib.SequenceMatcher(None, query.lower(), e.lower()).ratio()
        if query.lower() in e.lower():
            ratio = max(ratio, 0.9)
        if ratio > 0.3:
            scored.append((ratio, i, e))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {"line": i, "content": e} 
        for _, i, e in scored[:limit]
    ]
 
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
    table.add_row("", "/cache [status|clear]", "Token optimization & prompt cache")
    table.add_row("", "/sandbox <cmd>", "Isolated Docker container execution")

    table.add_row("🔌 Integrations", "/symbols <path>", "Parse AST symbols & file structure")
    table.add_row("", "/research <topic>", "Multi-source autonomous Deep Research report")
    table.add_row("", "/meeting <audio>", "Transcribe audio meeting notes & action items")
    table.add_row("", "/calendar [days]", "Sync Google Calendar schedule & events")
    table.add_row("", "/jira <ticket>", "Fetch & sync Jira / Asana issue tickets")
    table.add_row("", "/db [table]", "Structured CLI CRM & Database Engine")
    table.add_row("", "/mcp <cmd>", "Manage Model Context Protocol servers")
    table.add_row("", "/skills", "Manage persistent reusable skills")
    table.add_row("", "/gateway", "Omni-Channel HTTP/Telegram/Discord gateway")
    table.add_row("", "/fts <query>", "SQLite FTS5 full-text search index")
    table.add_row("", "/consolidate", "Auto memory consolidation & extraction")

    table.add_row("⚙️ Operations", "/export [html|svg]", "Export session as HTML page or SVG graphic")
    table.add_row("", "/tools", "Display active Tool Registry")
    table.add_row("", "/sessions", "List and switch active session state")
    table.add_row("", "/tokens", "Display token usage statistics")
    table.add_row("", "/clear", "Clear terminal screen")
    table.add_row("", "/help", "Display command help menu")

    console.print(table)

def print_tools_table(tools_list):
    table = Table(title="🔧 Cortex Tool Registry", border_style="cyan", box=box.ROUNDED)
    table.add_column("Tool Name", style="bold white")
    table.add_column("Dangerous", style="bold red", justify="center")
    table.add_column("Description", style="dim")
    for t in tools_list:
        table.add_row(t.name if hasattr(t, 'name') else t.get('name'), "YES" if getattr(t, 'is_dangerous', False) else "No", t.description if hasattr(t, 'description') else t.get('description'))
    console.print(table)

def print_history_table(results: List[Dict[str, Any]]):
    if not results:
        console.print("[dim]No history matches.[/dim]")
        return
    table = Table(title="Prompt History", border_style="cyan", box=box.ROUNDED)
    table.add_column("#", style="dim", width=4)
    table.add_column("Prompt", style="bright_white")
    for r in results:
        table.add_row(str(r["line"]), r["content"][:100])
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

def print_sessions(sessions: List[Any], current: str):
    table = Table(title="Sessions", border_style="cyan", box=box.ROUNDED)
    table.add_column("Session ID", style="bold white")
    table.add_column("Status", style="green")
    for s in sessions:
        s_id = s.get("id", str(s)) if isinstance(s, dict) else (getattr(s, "id", str(s)) if not isinstance(s, str) else s)
        status = "Active" if s_id == current else ""
        table.add_row(str(s_id), status)
    console.print(table)

def print_mcp_servers(servers: List[Any]):
    table = Table(title="MCP Servers", border_style="cyan", box=box.ROUNDED)
    table.add_column("Server Name", style="bold white")
    table.add_column("Status", style="green")
    for s in servers:
        if isinstance(s, dict):
            name = s.get("name", str(s))
            status = s.get("status", "configured")
        elif isinstance(s, str):
            name = s
            status = "configured"
        else:
            name = getattr(s, "name", str(s))
            status = getattr(s, "status", "configured")
        table.add_row(str(name), str(status))
    console.print(table)

def print_worktree_table(sessions: List[Any]):
    table = Table(title="🤖 Git Worktree Agent Sessions", border_style="cyan", box=box.ROUNDED)
    table.add_column("Session ID", style="bold white")
    table.add_column("Name", style="bold cyan")
    table.add_column("Branch", style="yellow")
    table.add_column("State", style="green")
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
    def __init__(self, model: str = "DeepSeek-V4-Pro", session: str = "default"):
        self.model = model
        self.session = session
        self.status = "ready"
        self.tokens_in = 0
        self.tokens_out = 0
        self.cost = 0.0
    def start(self):
        pass
    def stop(self):
        pass
    def update(self, **kwargs):
        for k, v in kwargs.items():
            setattr(self, k, v)
    def set_status(self, status: str):
        self.status = status
    def render(self) -> Text:
        return Text("")

status_bar = StatusBar()
