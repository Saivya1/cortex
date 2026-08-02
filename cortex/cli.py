import sys
import os

# Ensure UTF-8 output on Windows consoles
if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

import typer
from typing import Optional
from cortex.config import load_config, save_config, HISTORY_FILE, CONFIG_FILE
from cortex.agent import CortexAgent
from cortex.swarm_100 import Swarm100Engine
from cortex.shadow import ShadowEngine
from cortex.architect import FullStackArchitect
from cortex.workspace import workspace_mgr
from cortex.intent import intent_router
from cortex.tools import registry
from cortex.memory import memory_manager
from cortex.session import session_manager
from cortex.mcp import mcp_manager
from cortex.ui import (
    console,
    print_banner,
    print_user_msg,
    print_agent_msg,
    print_tool_call,
    print_tool_result,
    confirm_execution,
    status_bar,
    print_tools_table,
    print_help_menu,
    print_error,
    print_success,
    get_input_prompt,
    print_swarm_activation,
    print_architect_activation,
    print_shadow_activation,
    print_memories,
    print_token_stats,
    print_sessions,
    print_mcp_servers,
)
from rich.live import Live
from rich.panel import Panel
from rich import box

app = typer.Typer(
    name="cortex",
    help="Cortex - Autonomous AI Terminal Engine",
    add_completion=False
)

SLASH_COMMANDS = [
    "/audit", "/fix", "/plan", "/swarm", "/architect", "/shadow",
    "/meta", "/search", "/memory", "/skills", "/gateway", "/fts",
    "/sessions", "/tokens", "/mcp", "/model", "/personality",
    "/new", "/fork", "/resume", "/tools", "/clear", "/help"
]


# ─── Slash Command Completer ─────────────────────────────────────────────────

from prompt_toolkit.completion import Completer, Completion

class SlashOnlyCompleter(Completer):
    """Only trigger suggestions when user types '/'."""
    def __init__(self, commands):
        self.commands = commands

    def get_completions(self, document, complete_event):
        text = document.text_before_cursor
        if text.startswith("/"):
            word = text.lower()
            for cmd in self.commands:
                if cmd.lower().startswith(word):
                    yield Completion(cmd, start_position=-len(text), display=cmd)

slash_completer = SlashOnlyCompleter(SLASH_COMMANDS)


# ─── Chat Command ────────────────────────────────────────────────────────────

@app.command(name="chat", help="Start interactive Cortex REPL session")
def chat(
    auto_approve: bool = typer.Option(False, "--yes", "-y", help="Automatically approve dangerous tool executions")
):
    config = load_config()

    # Initialize or resume session
    if not session_manager.get_current_session():
        session_manager.create_session("default")
    current_session = session_manager.get_current_session()

    # Print beautiful banner
    print_banner(model=config.default_model, provider=config.default_provider, session_id=current_session)

    # Update status bar
    status_bar.update(model=config.default_model, session=current_session)
    status_bar.start()

    # Create agent
    agent = CortexAgent(config, auto_approve=auto_approve)

    # Override tool display functions for this agent
    original_print_tool_call = None
    original_print_tool_result = None

    def custom_print_tool_call(name, args, is_dangerous):
        print_tool_call(name, args, is_dangerous)
        status_bar.set_status("tool")

    def custom_print_tool_result(success, output, error=None):
        print_tool_result(success, output, error)
        status_bar.set_status("ready")

    # Get input prompt
    session = get_input_prompt(current_session)

    console.print("[dim]Type [bold cyan]/help[/bold cyan] for commands or [bold white]exit[/bold white] to quit.[/dim]\n")

    while True:
        try:
            # Update prompt with current session
            session = get_input_prompt(session_manager.get_current_session() or "default")

            user_input = session.prompt()
            cmd = user_input.strip()
            if not cmd:
                continue

            if cmd.lower() in ["exit", "quit", "q"]:
                console.print("\n[dim]Goodbye! 👋[/dim]\n")
                break

            # ─── Slash Commands ───────────────────────────────────────────
            if cmd.startswith("/"):
                parts = cmd.split(maxsplit=1)
                slash_cmd = parts[0].lower()
                arg = parts[1] if len(parts) > 1 else ""

                if slash_cmd == "/help":
                    print_help_menu()

                elif slash_cmd == "/clear":
                    console.clear()
                    print_banner(model=config.default_model, provider=config.default_provider,
                               session_id=session_manager.get_current_session())

                elif slash_cmd == "/tools":
                    print_tools_table(registry.list_tools())

                elif slash_cmd == "/audit":
                    target_path = arg or "."
                    prompt = f"Use the `audit_code` tool to perform a full security and quality audit on '{target_path}'."
                    print_user_msg(prompt)
                    status_bar.set_status("thinking")
                    agent.run_query(prompt)
                    status_bar.set_status("ready")

                elif slash_cmd == "/fix":
                    prompt = f"Diagnose and fix the following issue in the codebase: {arg}"
                    print_user_msg(prompt)
                    status_bar.set_status("thinking")
                    agent.run_query(prompt)
                    status_bar.set_status("ready")

                elif slash_cmd == "/plan":
                    prompt = f"Create a detailed technical implementation plan for: {arg}"
                    print_user_msg(prompt)
                    status_bar.set_status("thinking")
                    agent.run_query(prompt)
                    status_bar.set_status("ready")

                elif slash_cmd == "/search":
                    prompt = f"Use the `web_search` tool to search for: {arg}"
                    print_user_msg(prompt)
                    status_bar.set_status("thinking")
                    agent.run_query(prompt)
                    status_bar.set_status("ready")

                elif slash_cmd == "/swarm":
                    print_swarm_activation(arg or "Build project module", 100)
                    swarm_engine = Swarm100Engine(config, auto_approve=True)
                    swarm_engine.execute_swarm_100(arg or "Build project module", num_agents=100)
                    status_bar.set_status("done")

                elif slash_cmd == "/architect":
                    print_architect_activation(arg or "Build web app")
                    architect_engine = FullStackArchitect(config, auto_approve=True)
                    architect_engine.build_and_launch(arg or "Build web app")
                    status_bar.set_status("done")

                elif slash_cmd == "/shadow":
                    print_shadow_activation(arg or "python main.py")
                    shadow_engine = ShadowEngine(config, auto_approve=True)
                    shadow_engine.watch_and_heal(arg or "python main.py")
                    status_bar.set_status("done")

                elif slash_cmd == "/meta":
                    prompt = f"Use `create_custom_tool` to synthesize a new tool for: {arg}"
                    print_user_msg(prompt)
                    status_bar.set_status("thinking")
                    agent.run_query(prompt)
                    status_bar.set_status("ready")

                elif slash_cmd == "/memory":
                    if arg:
                        memories = memory_manager.search_memories(arg)
                        print_memories(memories, arg)
                    else:
                        memories = memory_manager.get_memories()
                        print_memories(memories)

                elif slash_cmd == "/sessions":
                    sessions = session_manager.list_sessions()
                    print_sessions(sessions, session_manager.get_current_session())

                elif slash_cmd == "/tokens":
                    days = int(arg) if arg else 7
                    stats = memory_manager.get_token_stats(days)
                    print_token_stats(stats)

                elif slash_cmd == "/mcp":
                    print_mcp_servers(mcp_manager.servers)

                elif slash_cmd == "/model":
                    if arg:
                        config.default_model = arg
                        save_config(config)
                        status_bar.update(model=arg)
                        print_success(f"Model set to: {arg}")
                    else:
                        console.print(f"\n[bold cyan]Current Model:[/bold cyan] [bright_white]{config.default_model}[/bright_white]")
                        console.print(f"[bold cyan]Provider:[/bold cyan] [bright_white]{config.default_provider}[/bright_white]\n")

                elif slash_cmd == "/personality":
                    if arg:
                        memory_manager.add_user_profile("personality", arg, "behavior", 1.0)
                        print_success(f"Personality set to: {arg}")
                    else:
                        profile = memory_manager.get_user_profile()
                        personality = profile.get("personality", "default")
                        console.print(f"\n[bold cyan]Current Personality:[/bold cyan] [bright_white]{personality}[/bright_white]\n")

                elif slash_cmd == "/new":
                    name = arg or f"session-{len(session_manager.list_sessions()) + 1}"
                    new_id = session_manager.create_session(name)
                    status_bar.update(session=new_id)
                    print_success(f"New session created: {new_id} ({name})")

                elif slash_cmd == "/fork":
                    index = int(arg) if arg else None
                    current = session_manager.get_current_session()
                    if current:
                        new_id = session_manager.fork_session(current, index)
                        if new_id:
                            status_bar.update(session=new_id)
                            print_success(f"Session forked: {new_id}")

                elif slash_cmd == "/resume":
                    if arg:
                        if session_manager.resume_session(arg):
                            status_bar.update(session=arg)
                            print_success(f"Resumed session: {arg}")
                        else:
                            print_error(f"Session '{arg}' not found.")
                    else:
                        sessions = session_manager.list_sessions()[:5]
                        print_sessions(sessions, session_manager.get_current_session())
                        console.print("[dim]Use /resume <id> to resume a session.[/dim]\n")

                else:
                    print_error(f"Unknown command '{slash_cmd}'", "Type /help for available commands.")

                # Print status bar
                console.print(status_bar.render())
                continue

            # ─── Normal Chat ──────────────────────────────────────────────
            current_session = session_manager.get_current_session()
            if current_session:
                session_manager.add_message(current_session, "user", cmd)

            print_user_msg(cmd)
            status_bar.set_status("thinking")

            # Parse intent
            parsed = intent_router.parse_intent(cmd)
            intent = parsed["intent"]

            if intent == "SWARM_100":
                print_swarm_activation(cmd, 100)
                swarm_engine = Swarm100Engine(config, auto_approve=True)
                swarm_engine.execute_swarm_100(cmd, num_agents=100)
            elif intent == "BUILD":
                print_architect_activation(cmd)
                architect_engine = FullStackArchitect(config, auto_approve=True)
                architect_engine.build_and_launch(cmd)
            elif intent == "FIX":
                print_shadow_activation(cmd)
                shadow_engine = ShadowEngine(config, auto_approve=True)
                shadow_engine.watch_and_heal(cmd)
            elif intent == "AUDIT":
                prompt = f"Use the `audit_code` tool to perform a full security and quality audit based on: {cmd}"
                print_user_msg(prompt)
                agent.run_query(prompt)
            elif intent == "PLAN":
                prompt = f"Create a detailed technical implementation plan for: {cmd}"
                print_user_msg(prompt)
                agent.run_query(prompt)
            else:
                agent.run_query(cmd)

            status_bar.set_status("ready")

            # Print status bar after each response
            console.print(status_bar.render())

        except (KeyboardInterrupt, EOFError):
            console.print("\n[dim]Session terminated. Type 'exit' to quit.[/dim]\n")
            continue
        except Exception as e:
            print_error(str(e))
            status_bar.set_status("error")
            console.print(status_bar.render())


# ─── Swarm100 Command ────────────────────────────────────────────────────────

@app.command(name="swarm100", help="Deploy 100 parallel sub-agent workers on a task")
def swarm100(
    task: str = typer.Argument(..., help="Task for 100-Sub-Agent Swarm Matrix to execute")
):
    config = load_config()
    print_swarm_activation(task, 100)
    swarm_engine = Swarm100Engine(config, auto_approve=True)
    swarm_engine.execute_swarm_100(task, num_agents=100)


# ─── Shadow Command ──────────────────────────────────────────────────────────

@app.command(name="shadow", help="Run command with Shadow Auto-Healer")
def shadow(
    command: str = typer.Argument(..., help="Terminal command to monitor and auto-heal on failure")
):
    config = load_config()
    print_shadow_activation(command)
    engine = ShadowEngine(config, auto_approve=True)
    engine.watch_and_heal(command)


# ─── Architect Command ───────────────────────────────────────────────────────

@app.command(name="architect", help="Prompt-to-Live-App Generator")
def architect(
    app_spec: str = typer.Argument(..., help="Description of full-stack app to build and launch")
):
    config = load_config()
    print_architect_activation(app_spec)
    architect_engine = FullStackArchitect(config, auto_approve=True)
    architect_engine.build_and_launch(app_spec)


# ─── Rollback Command ────────────────────────────────────────────────────────

@app.command(name="rollback", help="Undo all recent agent changes")
def rollback(
    tag: str = typer.Option("shadow_pre", "--tag", "-t", help="Snapshot tag to restore")
):
    workspace_mgr.rollback(tag=tag)
    print_success("Workspace rolled back successfully!")


# ─── Tools Command ───────────────────────────────────────────────────────────

@app.command(name="tools", help="List all tools available to Cortex")
def list_tools():
    print_tools_table(registry.list_tools())


# ─── Config Command ──────────────────────────────────────────────────────────

@app.command(name="config", help="Configure Cortex settings & API keys")
def configure(
    openrouter_key: Optional[str] = typer.Option(None, "--openrouter-key", help="Set OpenRouter API Key"),
    gemini_key: Optional[str] = typer.Option(None, "--gemini-key", help="Set Gemini API Key"),
    model: Optional[str] = typer.Option(None, "--model", help="Set default model"),
    provider: Optional[str] = typer.Option(None, "--provider", help="Set default provider"),
    auto_approve: Optional[bool] = typer.Option(None, "--auto-approve", help="Enable/disable auto-approval")
):
    config = load_config()
    updated = False

    if openrouter_key:
        config.openrouter_api_key = openrouter_key
        config.default_provider = "openrouter"
        updated = True
        print_success("Updated OpenRouter API Key")

    if gemini_key:
        config.gemini_api_key = gemini_key
        config.default_provider = "gemini"
        updated = True
        print_success("Updated Gemini API Key")

    if model:
        config.default_model = model
        updated = True
        print_success(f"Updated default model to: {model}")

    if provider:
        config.default_provider = provider
        updated = True
        print_success(f"Updated default provider to: {provider}")

    if auto_approve is not None:
        config.auto_approve = auto_approve
        updated = True
        print_success(f"Updated auto_approve to: {auto_approve}")

    if not updated:
        console.print()
        console.print(Panel(
            f"[bold cyan]Config File:[/bold cyan] [dim]{CONFIG_FILE}[/dim]\n"
            f"[bold cyan]Default Provider:[/bold cyan] [bright_white]{config.default_provider}[/bright_white]\n"
            f"[bold cyan]Default Model:[/bold cyan] [bright_white]{config.default_model}[/bright_white]\n"
            f"[bold cyan]Auto Approve:[/bold cyan] [bright_white]{config.auto_approve}[/bright_white]\n"
            f"[bold cyan]OpenRouter Key:[/bold cyan] {'[green]Configured[/green]' if config.openrouter_api_key else '[dim]Not set[/dim]'}\n"
            f"[bold cyan]Gemini Key:[/bold cyan] {'[green]Configured[/green]' if config.gemini_api_key else '[dim]Not set[/dim]'}",
            title="[bold]⚙ Configuration[/bold]",
            border_style="cyan",
            box=box.ROUNDED,
            padding=(1, 2)
        ))
        console.print()
    else:
        save_config(config)


# ─── Main Entry Point ────────────────────────────────────────────────────────

@app.callback(invoke_without_command=True)
def main(ctx: typer.Context):
    if ctx.invoked_subcommand is None:
        chat()


if __name__ == "__main__":
    app()
