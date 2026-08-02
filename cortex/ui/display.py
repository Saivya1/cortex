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
from rich.spinner import Spinner
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn, TimeElapsedColumn
from rich.table import Table
from rich.columns import Columns
from rich.text import Text
from rich.syntax import Syntax
from rich.rule import Rule
from rich.align import Align
from rich.style import Style
from rich import box
from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
from prompt_toolkit.key_binding import KeyBindings
from cortex.ui.audio import play_sound
from cortex.config import HISTORY_FILE

console = Console()

# ─── Color Scheme ───────────────────────────────────────────────────────────

CORTEX_COLORS = {
    "primary": "bold cyan",
    "secondary": "bold magenta",
    "accent": "bold green",
    "warning": "bold yellow",
    "error": "bold red",
    "info": "dim white",
    "success": "bold bright_green",
    "dim": "dim",
    "header": "bold bright_white",
}

# ─── ASCII Art Banner ────────────────────────────────────────────────────────

CORTEX_ART = """
+--------------------------------------------------------------+
|                                                              |
|   ██████╗ ██████╗ ██████╗ ████████╗███████╗██╗  ██╗          |
|  ██╔════╝██╔═══██╗██╔══██╗╚══██╔══╝██╔════╝╚██╗██╔╝          |
|  ██║     ██║   ██║██████╔╝   ██║   █████╗   ╚███╔╝           |
|  ██║     ██║   ██║██╔══██╗   ██║   ██╔══╝   ██╔██╗           |
|  ╚██████╗╚██████╔╝██║  ██║   ██║   ███████╗██╔╝ ██╗          |
|   ╚═════╝ ╚═════╝ ╚═╝  ╚═╝   ╚═╝   ╚══════╝╚═╝  ╚═╝          |
|                                                              |
|            Autonomous AI Terminal Engine                     |
+--------------------------------------------------------------+
"""

# ─── Banner ──────────────────────────────────────────────────────────────────

def print_banner(model: str = "Qwen3.5-397B-A17B", provider: str = "custom", session_id: str = None):
    """Print beautiful startup banner."""
    cwd = os.getcwd()

    # Clear screen
    console.clear()

    # ASCII Art with gradient effect
    console.print()
    for line in CORTEX_ART.split("\n"):
        console.print(f"[cyan]{line}[/cyan]")
        time.sleep(0.005)

    # Model & Provider info
    console.print()
    console.print(Panel(
        f"[bold cyan]Model:[/bold cyan] [bright_white]{model}[/bright_white]\n"
        f"[bold cyan]Provider:[/bold cyan] [bright_white]{provider}[/bright_white]\n"
        f"[bold cyan]Session:[/bold cyan] [bright_white]{session_id or 'default'}[/bright_white]\n"
        f"[bold cyan]Directory:[/bold cyan] [dim]{cwd}[/dim]",
        title="[bold]⚡ System Info[/bold]",
        border_style="cyan",
        box=box.ROUNDED,
        padding=(0, 2)
    ))

    # Quick commands reference
    console.print()
    console.print(Rule("[dim]Quick Start[/dim]", style="dim"))
    console.print()
    console.print("  [bold cyan]/help[/bold cyan]          → Show all commands")
    console.print("  [bold cyan]/search <q>[/bold cyan]    → Web search")
    console.print("  [bold cyan]/memory[/bold cyan]        → View memories")
    console.print("  [bold cyan]/tokens[/bold cyan]        → Usage analytics")
    console.print("  [bold cyan]exit[/bold cyan]           → Quit Cortex")
    console.print()
    console.print(Rule(style="dim cyan"))
    console.print()

    play_sound("success")


# ─── Streaming Text Output ───────────────────────────────────────────────────

def stream_text(text: str, speed: float = 0.008, color: str = "bright_white"):
    """Stream text with typewriter effect."""
    result = Text()
    for char in text:
        result.append(char, style=color)
        console.print(result, end="\r", overflow="ellipsis")
        time.sleep(speed)
    console.print()  # Final newline


def print_agent_msg(msg: str):
    """Print AI agent message with beautiful formatting."""
    console.print()

    # Parse code blocks for syntax highlighting
    if "```" in msg:
        parts = msg.split("```")
        content_parts = []
        for i, part in enumerate(parts):
            if i % 2 == 1:  # Code block
                # Extract language if present
                lines = part.split("\n", 1)
                lang = lines[0].strip() if lines else ""
                code = lines[1] if len(lines) > 1 else ""
                try:
                    syntax = Syntax(code, lang or "text", theme="monokai", padding=(1, 2))
                    content_parts.append(syntax)
                except Exception:
                    content_parts.append(Panel(code, title=lang or "code", border_style="dim", box=box.ROUNDED))
            else:  # Regular text
                if part.strip():
                    content_parts.append(Markdown(part))

        panel = Panel(
            Group(*content_parts),
            title="[bold cyan]🤖 Cortex[/bold cyan]",
            border_style="cyan",
            box=box.ROUNDED,
            padding=(1, 2),
            title_align="left"
        )
        console.print(panel)
    else:
        panel = Panel(
            Markdown(msg),
            title="[bold cyan]🤖 Cortex[/bold cyan]",
            border_style="cyan",
            box=box.ROUNDED,
            padding=(1, 2),
            title_align="left"
        )
        console.print(panel)

    console.print()
    play_sound("success")


# ─── User Message ────────────────────────────────────────────────────────────

def print_user_msg(msg: str):
    """Print user message with styling."""
    console.print()
    console.print(f"[bold bright_magenta]👤 You[/bold bright_magenta] [dim]→[/dim] [bright_white]{msg}[/bright_white]")
    console.print()


# ─── Tool Call Display ───────────────────────────────────────────────────────

def print_tool_call(name: str, args: dict, is_dangerous: bool):
    """Print tool call with animated spinner."""
    play_sound("tool")

    # Build args display
    args_display = []
    if args:
        for k, v in args.items():
            str_v = str(v)
            if len(str_v) > 50:
                str_v = str_v[:47] + "..."
            args_display.append(f"[dim]{k}[/dim]=[cyan]{str_v}[/cyan]")

    args_str = ", ".join(args_display) if args_display else "no args"

    danger_badge = " [bold red on yellow]⚠ DANGER[/bold red on yellow]" if is_dangerous else ""

    # Create tool call panel
    tool_panel = Panel(
        f"[bold white]{name}[/bold white]\n[dim]{args_str}[/dim]{danger_badge}",
        title="[bold cyan]⚙ Tool Call[/bold cyan]",
        border_style="cyan",
        box=box.ROUNDED,
        padding=(0, 2),
        title_align="left"
    )
    console.print(tool_panel)


def print_tool_result(success: bool, output: str, error: str = None):
    """Print tool result with beautiful formatting."""
    console.print()

    if success:
        clean_out = output.strip() if output else "Done"
        lines = clean_out.splitlines()

        # Show first 8 lines, then truncate
        display_lines = lines[:8]
        if len(lines) > 8:
            display_lines.append(f"[dim]... and {len(lines) - 8} more lines[/dim]")

        content = "\n".join(display_lines)

        result_panel = Panel(
            f"[bright_green]{content}[/bright_green]",
            title="[bold green]✅ Success[/bold green]",
            border_style="green",
            box=box.ROUNDED,
            padding=(0, 2),
            title_align="left"
        )
        console.print(result_panel)
        play_sound("success")
    else:
        err_msg = error or output
        lines = err_msg.splitlines()[:8]

        result_panel = Panel(
            "\n".join(f"[red]{line}[/red]" for line in lines),
            title="[bold red]❌ Error[/bold red]",
            border_style="red",
            box=box.ROUNDED,
            padding=(0, 2),
            title_align="left"
        )
        console.print(result_panel)
        play_sound("warning")

    console.print()


# ─── Meta Tool Synthesis ─────────────────────────────────────────────────────

def print_meta_synthesis(tool_name: str, code: str):
    """Print dynamic tool synthesis with celebration."""
    play_sound("meta")

    code_preview = "\n".join(code.splitlines()[:8])
    if len(code.splitlines()) > 8:
        code_preview += "\n..."

    syntax = Syntax(code_preview, "python", theme="monokai", padding=(1, 2))

    panel = Panel(
        Group(
            Text("[bold magenta]⚡ Dynamic Tool Synthesized![/bold magenta]"),
            Text(""),
            syntax
        ),
        title=f"[bold magenta]🔧 {tool_name}.py[/bold magenta]",
        border_style="magenta",
        box=box.ROUNDED,
        padding=(1, 2),
        title_align="left"
    )
    console.print(panel)
    console.print()


# ─── Confirmation ────────────────────────────────────────────────────────────

def confirm_execution(name: str, args: dict) -> bool:
    """Beautiful confirmation dialog."""
    play_sound("warning")

    console.print()

    # Build args display
    args_lines = []
    if args:
        for k, v in args.items():
            str_v = str(v)
            if len(str_v) > 60:
                str_v = str_v[:57] + "..."
            args_lines.append(f"  [cyan]{k}[/cyan]: [dim]{str_v}[/dim]")

    panel_content = f"[bold white]{name}[/bold white]\n\n"
    if args_lines:
        panel_content += "\n".join(args_lines) + "\n"
    panel_content += "\n[bold yellow]Allow this action?[/bold yellow]"

    panel = Panel(
        panel_content,
        title="[bold yellow]⚠ Permission Required[/bold yellow]",
        border_style="yellow",
        box=box.ROUNDED,
        padding=(1, 2),
        title_align="left"
    )
    console.print(panel)

    from rich.prompt import Confirm
    return Confirm.ask("[bold yellow]Execute?[/bold yellow]", default=False)


# ─── Status Bar ──────────────────────────────────────────────────────────────

class StatusBar:
    """Real-time status bar at bottom of terminal."""

    def __init__(self):
        self.model = "Qwen3.5-397B-A17B"
        self.provider = "custom"
        self.session = "default"
        self.tokens_in = 0
        self.tokens_out = 0
        self.cost = 0.0
        self.status = "ready"
        self._live: Optional[Live] = None
        self._running = False

    def start(self):
        """Start the status bar."""
        self._running = True
        # Status bar is rendered inline, not as Live

    def update(self, **kwargs):
        """Update status bar values."""
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)

    def render(self) -> str:
        """Render status bar as string."""
        status_icons = {
            "ready": "[green]●[/green]",
            "thinking": "[yellow]◌[/yellow]",
            "tool": "[cyan]◌[/cyan]",
            "error": "[red]●[/red]",
            "done": "[green]●[/green]",
        }

        icon = status_icons.get(self.status, "[dim]●[/dim]")

        return (
            f"\n[dim]{'─' * 70}[/dim]\n"
            f"{icon} [dim]Model:[/dim] [bright_white]{self.model}[/bright_white]  "
            f"[dim]│[/dim] [dim]Session:[/dim] [bright_white]{self.session}[/bright_white]  "
            f"[dim]│[/dim] [dim]Tokens:[/dim] [bright_white]{self.tokens_in + self.tokens_out:,}[/bright_white]  "
            f"[dim]│[/dim] [dim]Cost:[/dim] [bright_white]${self.cost:.4f}[/bright_white]"
        )

    def set_status(self, status: str):
        """Set current status."""
        self.status = status


status_bar = StatusBar()


# ─── Thinking Indicator ──────────────────────────────────────────────────────

def show_thinking(message: str = "Cortex is thinking"):
    """Show animated thinking indicator."""
    status_bar.set_status("thinking")
    return console.status(f"[bold cyan]{message}...[/bold cyan]", spinner="dots", spinner_style="cyan")


# ─── Progress Display ────────────────────────────────────────────────────────

def show_progress(task_name: str, total: int = 100):
    """Show beautiful progress bar."""
    return Progress(
        SpinnerColumn(spinner_style="cyan"),
        TextColumn("[bold cyan]{task.description}[/bold cyan]"),
        BarColumn(bar_width=40, complete_style="cyan", finished_style="green"),
        TaskProgressColumn(),
        TimeElapsedColumn(),
        console=console,
        transient=True
    )


# ─── Table Display ───────────────────────────────────────────────────────────

def print_tools_table(tools: list):
    """Print tools in a beautiful table."""
    table = Table(
        title="[bold cyan]🔧 Cortex Tool Registry[/bold cyan]",
        border_style="cyan",
        box=box.ROUNDED,
        header_style="bold cyan",
        show_lines=False
    )

    table.add_column("Tool Name", style="bold white", no_wrap=True)
    table.add_column("Dangerous", style="bold", justify="center", width=10)
    table.add_column("Description", style="dim")

    for tool in tools:
        danger_badge = "[bold red on yellow] YES [/bold red on yellow]" if tool.is_dangerous else "[dim]No[/dim]"
        table.add_row(tool.name, danger_badge, tool.description)

    console.print()
    console.print(table)
    console.print()


def print_help_menu():
    """Print beautiful help menu."""
    console.print()

    # Core Commands
    core_table = Table(box=box.ROUNDED, border_style="cyan", header_style="bold cyan", show_header=True)
    core_table.add_column("Command", style="bold white", width=20)
    core_table.add_column("Description", style="bright_white")

    core_commands = [
        ("/audit <path>", "Audit code for security & bugs"),
        ("/fix <issue>", "Diagnose, patch & re-test code"),
        ("/plan <goal>", "Generate architecture plan"),
        ("/search <query>", "Web search for info"),
        ("/tools", "Show tool registry"),
    ]
    for cmd, desc in core_commands:
        core_table.add_row(cmd, desc)

    # Agent Commands
    agent_table = Table(box=box.ROUNDED, border_style="magenta", header_style="bold magenta", show_header=True)
    agent_table.add_column("Command", style="bold white", width=20)
    agent_table.add_column("Description", style="bright_white")

    agent_commands = [
        ("/swarm <task>", "Deploy 100 parallel agents"),
        ("/architect <app>", "Build full-stack app"),
        ("/shadow <cmd>", "Auto-heal command errors"),
        ("/meta <tool>", "Synthesize custom tool"),
    ]
    for cmd, desc in agent_commands:
        agent_table.add_row(cmd, desc)

    # Memory & Session
    memory_table = Table(box=box.ROUNDED, border_style="green", header_style="bold green", show_header=True)
    memory_table.add_column("Command", style="bold white", width=20)
    memory_table.add_column("Description", style="bright_white")

    memory_commands = [
        ("/memory [q]", "View/search memories"),
        ("/sessions", "List all sessions"),
        ("/new [name]", "Create new session"),
        ("/fork [idx]", "Fork current session"),
        ("/resume <id>", "Resume a session"),
        ("/tokens [days]", "Token analytics"),
    ]
    for cmd, desc in memory_commands:
        memory_table.add_row(cmd, desc)

    # Settings
    settings_table = Table(box=box.ROUNDED, border_style="yellow", header_style="bold yellow", show_header=True)
    settings_table.add_column("Command", style="bold white", width=20)
    settings_table.add_column("Description", style="bright_white")

    settings_commands = [
        ("/model [name]", "Show/set model"),
        ("/personality [n]", "Set AI personality"),
        ("/mcp", "MCP server management"),
        ("/clear", "Clear screen"),
        ("/help", "Show this menu"),
    ]
    for cmd, desc in settings_commands:
        settings_table.add_row(cmd, desc)

    # Print all tables
    console.print(Panel(
        "[bold]📖 Command Reference[/bold]",
        border_style="cyan",
        box=box.ROUNDED,
        title_align="left"
    ))
    console.print()

    console.print("[bold cyan]Core Commands[/bold cyan]")
    console.print(core_table)
    console.print()

    console.print("[bold magenta]Agent Commands[/bold magenta]")
    console.print(agent_table)
    console.print()

    console.print("[bold green]Memory & Sessions[/bold green]")
    console.print(memory_table)
    console.print()

    console.print("[bold yellow]Settings[/bold yellow]")
    console.print(settings_table)
    console.print()


# ─── Error Display ───────────────────────────────────────────────────────────

def print_error(message: str, details: str = None):
    """Print beautiful error message."""
    console.print()

    content = f"[bold red]{message}[/bold red]"
    if details:
        content += f"\n\n[dim]{details}[/dim]"

    panel = Panel(
        content,
        title="[bold red]⚠ Error[/bold red]",
        border_style="red",
        box=box.ROUNDED,
        padding=(1, 2),
        title_align="left"
    )
    console.print(panel)
    console.print()
    play_sound("warning")


# ─── Success Display ─────────────────────────────────────────────────────────

def print_success(message: str):
    """Print beautiful success message."""
    console.print()

    panel = Panel(
        f"[bold green]{message}[/bold green]",
        title="[bold green]✅ Success[/bold green]",
        border_style="green",
        box=box.ROUNDED,
        padding=(1, 2),
        title_align="left"
    )
    console.print(panel)
    console.print()
    play_sound("success")


# ─── Input Prompt ────────────────────────────────────────────────────────────

class InputPrompt:
    """Input prompt wrapper with console detection."""

    def __init__(self, session_id: str = "default"):
        self.session_id = session_id
        self._session = None
        self._use_fallback = False
        self._init_prompt()

    def _init_prompt(self):
        """Initialize prompt with fallback."""
        from prompt_toolkit.formatted_text import FormattedText
        from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
        from prompt_toolkit.key_binding import KeyBindings

        bindings = KeyBindings()

        @bindings.add('escape', 'enter')
        def _(event):
            event.app.current_buffer.validate_and_handle()

        prompt = FormattedText([
            ('bold cyan', '> '),
            ('dim', f'[{self.session_id}] '),
            ('', ' '),
        ])

        try:
            self._session = PromptSession(
                prompt,
                history=FileHistory(str(HISTORY_FILE)),
                auto_suggest=AutoSuggestFromHistory(),
                key_bindings=bindings,
                multiline=False,
            )
        except Exception:
            self._use_fallback = True

    def prompt(self):
        """Get user input."""
        if self._use_fallback or self._session is None:
            # Simple fallback for non-console environments
            try:
                return input(f"> [{self.session_id}] ")
            except EOFError:
                return "exit"
        else:
            return self._session.prompt()


def get_input_prompt(session_id: str = "default"):
    """Create beautiful input prompt."""
    return InputPrompt(session_id)


# ─── Swarm Display ───────────────────────────────────────────────────────────

def print_swarm_activation(task: str, num_agents: int = 100):
    """Print beautiful swarm activation panel."""
    play_sound("meta")

    panel = Panel(
        f"[bold white]Task:[/bold white] {task}\n\n"
        f"[dim]Deploying {num_agents} concurrent sub-agent workers...[/dim]\n"
        f"[dim]Teams: Planners → Coders → Auditors → Testers[/dim]",
        title="[bold magenta]🐝 Swarm-100 Matrix Activated[/bold magenta]",
        border_style="magenta",
        box=box.ROUNDED,
        padding=(1, 2),
        title_align="left"
    )
    console.print(panel)
    console.print()


def print_architect_activation(app_spec: str):
    """Print beautiful architect activation panel."""
    play_sound("meta")

    panel = Panel(
        f"[bold white]Specification:[/bold white] {app_spec}\n\n"
        f"[dim]Building files → Installing dependencies → Launching server → Opening browser[/dim]",
        title="[bold cyan]🏗️ Full-Stack Architect Activated[/bold cyan]",
        border_style="cyan",
        box=box.ROUNDED,
        padding=(1, 2),
        title_align="left"
    )
    console.print(panel)
    console.print()


def print_shadow_activation(command: str):
    """Print beautiful shadow activation panel."""
    play_sound("meta")

    panel = Panel(
        f"[bold white]Monitoring:[/bold white] {command}\n\n"
        f"[dim]Running command → Intercepting errors → Auto-healing → Re-testing[/dim]",
        title="[bold magenta]👻 Shadow Agent Active[/bold magenta]",
        border_style="magenta",
        box=box.ROUNDED,
        padding=(1, 2),
        title_align="left"
    )
    console.print(panel)
    console.print()


# ─── Memory Display ──────────────────────────────────────────────────────────

def print_memories(memories: list, query: str = None):
    """Print memories in beautiful format."""
    if not memories:
        console.print("[dim]No memories found.[/dim]\n")
        return

    console.print()
    if query:
        console.print(f"[bold cyan]Memories matching '{query}':[/bold cyan]\n")
    else:
        console.print(f"[bold cyan]All Memories ({len(memories)}):[/bold cyan]\n")

    for i, m in enumerate(memories, 1):
        importance_bars = "█" * m.get("importance", 1) + "░" * (5 - m.get("importance", 1))
        console.print(
            f"  [dim]{i:2d}.[/dim] [{m.get('category', 'general')}] "
            f"{m.get('content', '')} "
            f"[dim]{importance_bars}[/dim]"
        )
    console.print()


# ─── Token Stats Display ─────────────────────────────────────────────────────

def print_token_stats(stats: dict):
    """Print token usage statistics beautifully."""
    console.print()
    console.print("[bold cyan]📊 Token Usage Analytics[/bold cyan]\n")

    if stats.get("by_model"):
        table = Table(box=box.ROUNDED, border_style="cyan", header_style="bold cyan")
        table.add_column("Model", style="bright_white")
        table.add_column("Input Tokens", justify="right", style="dim")
        table.add_column("Output Tokens", justify="right", style="dim")
        table.add_column("Total", justify="right", style="bold white")
        table.add_column("Cost", justify="right", style="green")

        for m in stats["by_model"]:
            total = m.get("total_input", 0) + m.get("total_output", 0)
            table.add_row(
                m["model"],
                f"{m.get('total_input', 0):,}",
                f"{m.get('total_output', 0):,}",
                f"{total:,}",
                f"${m.get('total_cost', 0):.4f}"
            )
        console.print(table)

    if stats.get("summary"):
        console.print()
        summary = stats["summary"]
        total_tokens = summary.get("total", 0)
        total_cost = summary.get("total_cost", 0)
        console.print(f"  [dim]Total:[/dim] [bright_white]{total_tokens:,} tokens[/bright_white]  "
                     f"[dim]│[/dim] [dim]Cost:[/dim] [green]${total_cost:.4f}[/green]\n")


# ─── Session Display ─────────────────────────────────────────────────────────

def print_sessions(sessions: list, current_id: str = None):
    """Print sessions list beautifully."""
    if not sessions:
        console.print("[dim]No sessions found.[/dim]\n")
        return

    console.print()
    console.print("[bold cyan]📁 Sessions[/bold cyan]\n")

    for s in sessions:
        current_marker = " [bold yellow]← current[/bold yellow]" if s["id"] == current_id else ""
        console.print(
            f"  [bold white]{s['id']}[/bold white]{current_marker}\n"
            f"    [dim]Name:[/dim] {s['name']}  "
            f"[dim]│[/dim] [dim]Messages:[/dim] {s['message_count']}  "
            f"[dim]│[/dim] [dim]Tokens:[/dim] {s.get('total_tokens', 0):,}  "
            f"[dim]│[/dim] [dim]Updated:[/dim] {s['updated_at']}\n"
        )


# ─── MCP Display ─────────────────────────────────────────────────────────────

def print_mcp_servers(servers: dict):
    """Print MCP servers beautifully."""
    console.print()
    console.print("[bold cyan]🔌 MCP Servers[/bold cyan]\n")

    if not servers:
        console.print("[dim]No MCP servers configured.[/dim]")
        console.print("[dim]Add one: /mcp add <name> <command> [args][/dim]\n")
        return

    for name, server in servers.items():
        status_icon = "[bold green]●[/bold green]" if server.initialized else "[dim]○[/dim]"
        status_text = "running" if server.initialized else "stopped"
        console.print(f"  {status_icon} [bright_white]{name}[/bright_white] [dim]— {status_text}[/dim]")
    console.print()


# ─── Export all public functions ─────────────────────────────────────────────

__all__ = [
    "console",
    "print_banner",
    "print_user_msg",
    "print_agent_msg",
    "print_tool_call",
    "print_tool_result",
    "print_meta_synthesis",
    "confirm_execution",
    "status_bar",
    "StatusBar",
    "show_thinking",
    "show_progress",
    "print_tools_table",
    "print_help_menu",
    "print_error",
    "print_success",
    "get_input_prompt",
    "print_swarm_activation",
    "print_architect_activation",
    "print_shadow_activation",
    "print_memories",
    "print_token_stats",
    "print_sessions",
    "print_mcp_servers",
]
