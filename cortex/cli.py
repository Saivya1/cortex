import sys
import os
import json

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
from cortex.skills import skill_manager
from cortex.memory_fts import fts_memory
from cortex.gateway import get_gateway
from cortex.agent_manager import agent_manager, print_worktree_table
from cortex.llm.provider import auth_rotator
from cortex.memory_vector import vector_memory
from cortex.twitter.automation_skill import twitter_automation_skill  # noqa: E402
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
    export_session,
    search_history,
    print_history_table,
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
    "/mcp", "/symbols", "/consolidate", "/sandbox", "/auth", "/cache",
    "/research", "/meeting", "/calendar", "/jira", "/db",
    "/worktree", "/agent", "/dashboard", "/vision",
    "/sessions", "/tokens", "/model", "/personality",
    "/new", "/fork", "/resume", "/tools", "/clear", "/help", "/export",
    "/history", "/twitter-automation", "/twitter", "/commit"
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

    # Get input prompt with slash autocompleter
    session = get_input_prompt(current_session, completer=slash_completer)

    console.print("[dim]Type [bold cyan]/help[/bold cyan] for commands or [bold white]exit[/bold white] to quit.[/dim]\n")
    pending_default = ""
    while True:
        try:
            # Update prompt with current session and slash autocompleter
            session = get_input_prompt(session_manager.get_current_session() or "default", completer=slash_completer)
            user_input = session.prompt(default=pending_default)
            pending_default = ""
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
                    if not arg:
                        print_mcp_servers(mcp_manager.servers)
                    else:
                        parts = arg.split(maxsplit=1)
                        subcmd = parts[0].lower() if parts else ""
                        subarg = parts[1] if len(parts) > 1 else ""
                        if subcmd == "list":
                            print_mcp_servers(mcp_manager.servers)
                        elif subcmd == "add":
                            try:
                                server_info = subarg.split(",")
                                name = server_info[0].strip()
                                cmd = server_info[1].strip() if len(server_info) > 1 else "node"
                                args_list = [a.strip() for a in server_info[2].split()] if len(server_info) > 2 else []
                                tool = registry.get_tool("add_mcp_server")
                                result = tool.execute(name=name, command=cmd, args=args_list)
                                print_success(result.output) if result.success else print_error(result.error)
                            except Exception as e:
                                print_error(f"Usage: /mcp add <name>,<command>,[args...]")
                        elif subcmd == "start":
                            tool = registry.get_tool("start_mcp_server")
                            result = tool.execute(name=subarg or arg)
                            print_success(result.output) if result.success else print_error(result.error)
                        elif subcmd == "stop":
                            tool = registry.get_tool("stop_mcp_server")
                            result = tool.execute(name=subarg or arg)
                            print_success(result.output) if result.success else print_error(result.error)
                        elif subcmd == "remove":
                            tool = registry.get_tool("remove_mcp_server")
                            result = tool.execute(name=subarg or arg)
                            print_success(result.output) if result.success else print_error(result.error)
                        else:
                            print_error(f"Unknown /mcp command: {subcmd}. Use: list, add, start, stop, remove")

                elif slash_cmd == "/symbols":
                    if not arg:
                        print_error("Usage: /symbols <file_path> [symbol_name]")
                    else:
                        parts = arg.split(maxsplit=1)
                        file_path = parts[0]
                        symbol = parts[1] if len(parts) > 1 else ""
                        if symbol:
                            tool = registry.get_tool("find_symbol_definition")
                            result = tool.execute(symbol_name=symbol, root_dir=".")
                            console.print(Panel(result.output, title=f"[bold]🔍 Symbol Search: {symbol}[/bold]", border_style="cyan"))
                        else:
                            tool = registry.get_tool("analyze_file_structure")
                            result = tool.execute(path=file_path)
                            console.print(Panel(result.output, title=f"[bold]📊 Symbol Analysis: {file_path}[/bold]", border_style="cyan"))

                elif slash_cmd == "/consolidate":
                    session_target = arg or session_manager.get_current_session() or "default"
                    tool = registry.get_tool("consolidate_memories")
                    result = tool.execute(session_id=session_target)
                    print_success(result.output) if result.success else print_error(result.error)
                    if result.success:
                        # Also show vector memory stats after consolidation
                        tool_recall = registry.get_tool("recall_memories")
                        if tool_recall:
                            recall_result = tool_recall.execute(query="session consolidation")
                            if recall_result.success:
                                console.print(Panel(recall_result.output, title="[bold]🧠 Vector Memory Updated[/bold]", border_style="green"))

                elif slash_cmd == "/sandbox":
                    if not arg:
                        print_error("Usage: /sandbox <command> [image_name]")
                    else:
                        parts = arg.split(maxsplit=1)
                        command = parts[0]
                        image = parts[1] if len(parts) > 1 else "python:3.11-slim"
                        tool = registry.get_tool("execute_sandboxed_command")
                        result = tool.execute(command=command, image=image)
                        if result.success:
                            console.print(Panel(result.output, title=f"[bold]🐳 Sandbox Result[/bold]", border_style="green"))
                        else:
                            print_error(result.error or result.output)

                elif slash_cmd == "/worktree":
                    if not arg:
                        print_worktree_table(agent_manager.list_worktrees())
                    else:
                        parts = arg.split(maxsplit=1)
                        subcmd = parts[0].lower() if parts else ""
                        subarg = parts[1] if len(parts) > 1 else ""
                        if subcmd == "create":
                            try:
                                name_parts = subarg.split() if subarg else []
                                name = name_parts[0] if name_parts else None
                                branch = name_parts[1] if len(name_parts) > 1 else None
                                session = agent_manager.create_worktree(name=name, branch=branch)
                                print_success(f"Worktree created: {session.name} (branch: {session.branch}, id: {session.id})")
                            except Exception as e:
                                print_error(str(e))
                        elif subcmd == "list":
                            print_worktree_table(agent_manager.list_worktrees())
                        elif subcmd == "start":
                            sid = subarg.strip() if subarg else None
                            if sid:
                                if agent_manager.start_worktree(sid):
                                    print_success(f"Worktree {sid} marked as busy")
                                else:
                                    print_error(f"Worktree {sid} not found")
                        elif subcmd == "stop":
                            sid = subarg.strip() if subarg else None
                            if sid:
                                if agent_manager.stop_worktree(sid):
                                    print_success(f"Worktree {sid} marked as idle")
                                else:
                                    print_error(f"Worktree {sid} not found")
                        elif subcmd == "remove":
                            sid = subarg.strip() if subarg else None
                            if sid:
                                if agent_manager.remove_worktree(sid):
                                    print_success(f"Worktree {sid} removed")
                                else:
                                    print_error(f"Worktree {sid} not found")
                        elif subcmd == "merge":
                            sid = subarg.strip() if subarg else None
                            if sid:
                                try:
                                    agent_manager.merge_worktree(sid)
                                    print_success(f"Worktree {sid} merged to main")
                                except Exception as e:
                                    print_error(str(e))
                        elif subcmd == "prune":
                            count = agent_manager.prune_orphaned()
                            print_success(f"Pruned {count} orphaned worktrees")
                        else:
                            print_error(f"Unknown /worktree command: {subcmd}. Use: create, list, start, stop, remove, merge, prune")

                elif slash_cmd == "/agent":
                    if not arg:
                        status = agent_manager.get_status()
                        console.print(Panel(
                            f"[bold cyan]Total Sessions:[/bold cyan] {status['total_sessions']}\n"
                            f"[bold cyan]Idle:[/bold cyan] {status['states']['idle']} | "
                            f"[bold cyan]Busy:[/bold cyan] {status['states']['busy']} | "
                            f"[bold cyan]Retry:[/bold cyan] {status['states']['retry']} | "
                            f"[bold cyan]Offline:[/bold cyan] {status['states']['offline']} | "
                            f"[bold cyan]Waiting:[/bold cyan] {status['states']['waiting']}\n"
                            f"[bold cyan]Worktrees Dir:[/bold cyan] {status['worktrees_dir']}\n"
                            f"[bold cyan]Config:[/bold cyan] {status['config_file']}",
                            title="[bold]🤖 Agent Manager Status[/bold]",
                            border_style="cyan"
                        ))
                    else:
                        parts = arg.split(maxsplit=1)
                        subcmd = parts[0].lower() if parts else ""
                        subarg = parts[1] if len(parts) > 1 else ""
                        if subcmd == "status":
                            status = agent_manager.get_status()
                            console.print(Panel(
                                f"Total: {status['total_sessions']}\n"
                                f"States: {json.dumps(status['states'])}",
                                title="[bold]Agent Status[/bold]",
                                border_style="cyan"
                            ))
                        else:
                            print_error(f"Unknown /agent command: {subcmd}. Use: status")

                elif slash_cmd == "/dashboard":
                    if not arg:
                        import webbrowser
                        print_success("Starting Cortex Dashboard on http://localhost:8080")
                        print("Press Ctrl+C to stop the dashboard server")
                        from cortex.dashboard import start_dashboard
                        try:
                            webbrowser.open("http://localhost:8080")
                        except:
                            pass
                        start_dashboard()
                    else:
                        parts = arg.split(maxsplit=1)
                        subcmd = parts[0].lower() if parts else ""
                        if subcmd == "start":
                            print_success("Starting Cortex Dashboard...")
                            from cortex.dashboard import start_dashboard
                            start_dashboard()
                        else:
                            print_error(f"Unknown /dashboard command: {subcmd}. Use: start")

                elif slash_cmd == "/auth":
                    if not arg:
                        status = auth_rotator.get_status()
                        pools_str = "\n".join(f"  • [cyan]{p}:[/cyan] {count} key(s) pooled (Active key #{status['active_indices'].get(p, 0)+1})" for p, count in status['pools'].items())
                        console.print(Panel(
                            f"[bold cyan]🔑 Multi-Auth Key Rotator Status:[/bold cyan]\n{pools_str}\n\n"
                            "[dim]Commands:[/dim]\n"
                            "  • `/auth add <provider> <key>` — Add API key to pool\n"
                            "  • `/auth rotate <provider>`   — Force key rotation",
                            title="[bold]🔑 Multi-Auth Load Balancer[/bold]",
                            border_style="cyan"
                        ))
                    else:
                        parts = arg.split(maxsplit=2)
                        subcmd = parts[0].lower() if parts else ""
                        if subcmd == "add" and len(parts) >= 3:
                            provider, key = parts[1], parts[2]
                            auth_rotator.add_key(provider, key)
                            print_success(f"Added API key to '{provider}' pool successfully!")
                        elif subcmd == "rotate" and len(parts) >= 2:
                            provider = parts[1]
                            new_key = auth_rotator.rotate_key(provider, "Manual Trigger")
                            if new_key:
                                print_success(f"Rotated key for '{provider}'!")
                            else:
                                print_error(f"No additional keys found in pool for '{provider}'")
                        else:
                            print_error("Usage: /auth or /auth add <provider> <key> or /auth rotate <provider>")

                elif slash_cmd == "/cache":
                    from cortex.cache import response_cache
                    if not arg or arg.lower() == "status":
                        stats = response_cache.get_cache_stats()
                        console.print(Panel(
                            f"[bold cyan]⚡ Cortex Prompt/Response Cache Stats:[/bold cyan]\n"
                            f"  • [dim]Cache Enabled:[/dim] {'✅ Yes' if stats['enabled'] else '❌ No'}\n"
                            f"  • [dim]Cached Prompts:[/dim] [cyan]{stats['cached_prompts']}[/cyan]\n"
                            f"  • [dim]Cache Hits:[/dim] [green]{stats['cache_hits']}[/green]\n"
                            f"  • [dim]Estimated Tokens Saved:[/dim] [bold yellow]{stats['estimated_tokens_saved']:,}[/bold yellow] tokens\n"
                            f"  • [dim]Database File:[/dim] {stats['db_file']}\n\n"
                            "[dim]Commands:[/dim]\n"
                            "  • `/cache clear` — Flush cached responses",
                            title="[bold]⚡ Token Optimization Engine[/bold]",
                            border_style="cyan"
                        ))
                    elif arg.lower() == "clear":
                        cleared = response_cache.clear_cache()
                        print_success(f"Cleared {cleared} cached prompt responses!")
                    else:
                        print_error("Usage: /cache or /cache clear")

                elif slash_cmd == "/research":
                    if not arg:
                        print_error("Usage: /research <topic>")
                    else:
                        tool = registry.get_tool("deep_research")
                        result = tool.execute(topic=arg)
                        if result.success:
                            console.print(Panel(result.output, title="[bold]🔬 Deep Research Report[/bold]", border_style="cyan"))
                        else:
                            print_error(result.error or result.output)

                elif slash_cmd == "/meeting":
                    if not arg:
                        print_error("Usage: /meeting <audio_file_path>")
                    else:
                        tool = registry.get_tool("transcribe_audio_meeting")
                        result = tool.execute(audio_path=arg)
                        if result.success:
                            console.print(Panel(result.output, title="[bold]🎙️ Meeting Transcriber[/bold]", border_style="green"))
                        else:
                            print_error(result.error or result.output)

                elif slash_cmd == "/calendar":
                    days = int(arg) if arg and arg.isdigit() else 1
                    tool = registry.get_tool("get_calendar_events")
                    result = tool.execute(days=days)
                    if result.success:
                        console.print(Panel(result.output, title="[bold]📅 Google Calendar Schedule[/bold]", border_style="cyan"))
                    else:
                        print_error(result.error or result.output)

                elif slash_cmd == "/jira":
                    if not arg:
                        print_error("Usage: /jira <ticket_id> [status] [comment]")
                    else:
                        parts = arg.split(maxsplit=2)
                        t_id = parts[0]
                        if len(parts) > 1:
                            status = parts[1]
                            comment = parts[2] if len(parts) > 2 else ""
                            tool = registry.get_tool("update_jira_ticket")
                            result = tool.execute(ticket_id=t_id, status=status, comment=comment)
                        else:
                            tool = registry.get_tool("fetch_jira_ticket")
                            result = tool.execute(ticket_id=t_id)
                        
                        if result.success:
                            console.print(Panel(result.output, title="[bold]📋 Jira & Asana Sync[/bold]", border_style="yellow"))
                        else:
                            print_error(result.error or result.output)

                elif slash_cmd == "/db":
                    table_target = arg or "crm_leads"
                    tool = registry.get_tool("query_structured_db")
                    result = tool.execute(table_name=table_target)
                    if result.success:
                        console.print(Panel(result.output, title=f"[bold]📊 CLI Database: {table_target}[/bold]", border_style="cyan"))
                    else:
                        print_error(result.error or result.output)

                elif slash_cmd == "/vision":
                    if not arg:
                        print_error("Usage: /vision <image_path> [prompt]")
                    else:
                        parts = arg.split(maxsplit=1)
                        image_path = parts[0]
                        prompt = parts[1] if len(parts) > 1 else "Describe this image in detail. Include any text, objects, UI elements, code, diagrams, or other visual information."
                        tool = registry.get_tool("analyze_image")
                        result = tool.execute(path=image_path, prompt=prompt)
                        if result.success:
                            console.print(Panel(result.output, title=f"[bold]🖼 Vision Analysis[/bold]", border_style="cyan"))
                        else:
                            print_error(result.error or result.output)

                elif slash_cmd == "/skills":
                    parts = arg.split(maxsplit=1)
                    subcmd = parts[0].lower() if parts else "list"
                    subarg = parts[1] if len(parts) > 1 else ""
                    
                    if subcmd == "create":
                        if not subarg:
                            print_error("Usage: /skills create <name> | <description> | <instructions>")
                        else:
                            try:
                                name, desc, instr = subarg.split(" | ", 2)
                                tool = registry.get_tool("create_skill")
                                result = tool.execute(name=name.strip(), description=desc.strip(), instructions=instr.strip())
                                print_success(result.output) if result.success else print_error(result.error)
                            except ValueError:
                                print_error("Usage: /skills create <name> | <description> | <instructions>")
                    
                    elif subcmd == "load":
                        if not subarg:
                            print_error("Usage: /skills load <name>")
                        else:
                            tool = registry.get_tool("load_skill")
                            result = tool.execute(name=subarg.strip())
                            if result.success:
                                console.print(Panel(result.output, title=f"[bold]Skill: {subarg}[/bold]", border_style="cyan"))
                            else:
                                print_error(result.error)
                    
                    elif subcmd == "delete":
                        if not subarg:
                            print_error("Usage: /skills delete <name>")
                        else:
                            tool = registry.get_tool("delete_skill")
                            result = tool.execute(name=subarg.strip())
                            print_success(result.output) if result.success else print_error(result.error)
                    
                    elif subcmd in ["enable", "disable"]:
                        if not subarg:
                            print_error(f"Usage: /skills {subcmd} <name>")
                        else:
                            tool = registry.get_tool("toggle_skill")
                            result = tool.execute(name=subarg.strip(), active=(subcmd == "enable"))
                            print_success(result.output) if result.success else print_error(result.error)
                    
                    else:
                        tool = registry.get_tool("list_skills")
                        result = tool.execute(active_only=(subcmd != "all"))
                        console.print(Panel(result.output or "No skills found.", title="[bold]📚 Skill Library[/bold]", border_style="cyan"))

                elif slash_cmd == "/gateway":
                    parts = arg.split(maxsplit=1)
                    subcmd = parts[0].lower() if parts else "status"
                    subarg = parts[1] if len(parts) > 1 else ""
                    
                    if subcmd == "start":
                        host_port = subarg.split() if subarg else []
                        host = host_port[0] if host_port else "0.0.0.0"
                        port = int(host_port[1]) if len(host_port) > 1 else 8080
                        tool = registry.get_tool("gateway_start")
                        result = tool.execute(host=host, port=port)
                        print_success(result.output) if result.success else print_error(result.error)
                    
                    elif subcmd == "stop":
                        tool = registry.get_tool("gateway_stop")
                        result = tool.execute()
                        print_success(result.output) if result.success else print_error(result.error)
                    
                    elif subcmd == "trigger":
                        if not subarg:
                            print_error("Usage: /gateway trigger <prompt>")
                        else:
                            tool = registry.get_tool("gateway_trigger")
                            result = tool.execute(prompt=subarg)
                            console.print(Panel(result.output or "No output", title="[bold]Gateway Result[/bold]", border_style="green" if result.success else "red"))

                    elif subcmd == "poll":
                        poll_parts = subarg.split(maxsplit=1)
                        poll_action = poll_parts[0].lower() if poll_parts else "start"
                        if poll_action == "start":
                            tool = registry.get_tool("gateway_poll_start")
                            result = tool.execute()
                            print_success(result.output) if result.success else print_error(result.error)
                        elif poll_action == "stop":
                            tool = registry.get_tool("gateway_poll_stop")
                            result = tool.execute()
                            print_success(result.output) if result.success else print_error(result.error)
                        else:
                            print_error("Usage: /gateway poll [start|stop]")

                    else:
                        tool = registry.get_tool("gateway_status")
                        result = tool.execute()
                        console.print(Panel(result.output, title="[bold]🌐 Gateway Status[/bold]", border_style="cyan"))

                elif slash_cmd == "/fts":
                    parts = arg.split(maxsplit=1)
                    subcmd = parts[0].lower() if parts else "search"
                    subarg = parts[1] if len(parts) > 1 else ""
                    
                    if subcmd == "search":
                        if not subarg:
                            print_error("Usage: /fts search <query> [session_id]")
                        else:
                            query_parts = subarg.split(maxsplit=1)
                            query = query_parts[0]
                            session_id = query_parts[1] if len(query_parts) > 1 else None
                            tool = registry.get_tool("search_fts_memory")
                            result = tool.execute(query=query, session_id=session_id)
                            console.print(Panel(result.output, title=f"[bold]🔍 FTS Search: {query}[/bold]", border_style="cyan"))
                    
                    elif subcmd == "stats":
                        tool = registry.get_tool("fts_memory_stats")
                        result = tool.execute()
                        console.print(Panel(result.output, title="[bold]📊 FTS Statistics[/bold]", border_style="cyan"))
                    
                    elif subcmd == "clear":
                        if not subarg:
                            print_error("Usage: /fts clear <session_id>")
                        else:
                            tool = registry.get_tool("clear_fts_session")
                            result = tool.execute(session_id=subarg.strip())
                            print_success(result.output) if result.success else print_error(result.error)
                    
                    else:
                        print_error(f"Unknown FTS command: {subcmd}. Use: search, stats, clear")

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

                elif slash_cmd == "/export":
                    fmt = arg.strip().lower() if arg else "html"
                    if fmt not in ("html", "svg"):
                        print_error("Usage: /export [html|svg]")
                    else:
                        filepath = export_session(fmt)
                        print_success(f"Session exported to: {filepath}")
                
                elif slash_cmd == "/history":
                    # If no query given, return last [limit] queries
                    results = search_history(arg, limit = 20)
                    print_history_table(results)
                    if results:
                        choice = console.input("Load #: ").strip()
                        selected = next(
                            (r for r in results if str(r["line"]) == choice), None)
                        if selected:
                            pending_default = selected["content"]

                elif slash_cmd in ["/twitter-automation", "/twitter"]:
                    import asyncio
                    result = asyncio.run(twitter_automation_skill.execute(slash_cmd, arg))
                    console.print(result)

                elif slash_cmd == "/commit":
                    repo_dir = os.getcwd()
                    diff_res = registry.get_tool("get_git_diff").execute(repo_dir=repo_dir)
                    if not diff_res.success:
                        print_error(diff_res.error)
                        continue

                    prompt = (
                        "Generate a conventional commit message (type(scope): subject) for this diff. "
                        "Output ONLY the message, no quotes, no markdown, no explanation:\n\n"
                        f"{diff_res.output[:8000]}"
                    )
                    msg = agent.run_query(prompt).strip().strip('"\'')
                    status_bar.set_status("ready")

                    if confirm_execution("git_commit", {"message": msg}):
                        cres = registry.get_tool("git_commit").execute(message=msg, repo_dir=repo_dir)
                        if cres.success:
                            print_success(cres.output)
                        else:
                            print_error(cres.error)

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
