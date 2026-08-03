import asyncio
import json
from typing import Dict, Any, List, Optional
from cortex.twitter import TwitterAutomationManager, AUTOMATION_TEMPLATES
from cortex.twitter import TwitterConfig
from cortex.ui import console, print_success, print_error


TWITTER_AUTOMATION_SKILL = {
    "name": "twitter_automation",
    "description": "Step-by-step Twitter/X automation setup and management. Guides users through creating automations for posting, liking, following, and retweeting.",
    "instructions": """# Twitter Automation Skill

This skill helps users set up Twitter automations step by step.

## Commands

- `setup` - Interactive step-by-step automation setup
- `create <type> <name> [params]` - Create automation directly
- `list` - List all automations
- `run <id>` - Start an automation
- `stop <id>` - Stop an automation
- `stop-all` - Stop all running automations
- `status <id>` - Check automation status
- `delete <id>` - Delete an automation
- `templates` - Show available automation templates
- `login` - Configure Twitter authentication
- `logout` - Clear Twitter credentials

## Automation Types

1. **post** - Auto-post tweets from a list
2. **like** - Auto-like tweets matching search
3. **follow** - Auto-follow users from search
4. **retweet** - Auto-retweet matching tweets
5. **search_auto** - Smart automation (like + retweet + follow)

## Usage Examples

```
/twitter-automation setup
/twitter-automation create like "Auto-like Python tweets" --query "#python" --count 5 --interval 30
/twitter-automation list
/twitter-automation run abc123
/twitter-automation stop abc123
/twitter-automation stop-all
/twitter-automation status abc123
/twitter-automation delete abc123
/twitter-automation templates
/twitter-automation login --token YOUR_AUTH_TOKEN
/twitter-automation login --user USERNAME --pass PASSWORD
/twitter-automation logout
```
""",
}


class TwitterAutomationSkill:
    """Interactive Twitter automation skill."""

    def __init__(self):
        self.steps = []
        self.current_step = 0
        self.config_data = {}
        self.is_setup_mode = False

    async def execute(self, command: str, args: str) -> str:
        """Execute twitter automation commands."""
        parts = args.strip().split(maxsplit=1) if args.strip() else ["help"]
        subcmd = parts[0].lower()
        subargs = parts[1] if len(parts) > 1 else ""

        if subcmd == "setup":
            return await self._interactive_setup()
        elif subcmd == "create":
            return await self._create_automation(subargs)
        elif subcmd == "list":
            return self._list_automations()
        elif subcmd == "run":
            return await self._run_automation(subargs)
        elif subcmd == "stop":
            return await self._stop_automation(subargs)
        elif subcmd == "stop-all":
            return self._stop_all()
        elif subcmd == "status":
            return self._get_status(subargs)
        elif subcmd == "delete":
            return self._delete_automation(subargs)
        elif subcmd == "templates":
            return self._show_templates()
        elif subcmd == "login":
            return await self._login(subargs)
        elif subcmd == "logout":
            return self._logout()
        elif subcmd == "help":
            return self._help()
        else:
            return f"Unknown command: {subcmd}. Use /twitter-automation help"

    async def _interactive_setup(self) -> str:
        """Interactive step-by-step setup wizard."""
        lines = [
            "",
            "[bold cyan]🐦 Twitter Automation Setup Wizard[/bold cyan]",
            "",
            "This wizard will guide you through creating a Twitter automation.",
            "",
        ]

        # Step 1: Check authentication
        config = TwitterConfig()
        if not config.is_authenticated:
            lines.append("[yellow]⚠️  You're not logged in to Twitter.[/yellow]")
            lines.append("First, authenticate with:")
            lines.append("  [cyan]/twitter-automation login --token YOUR_AUTH_TOKEN[/cyan]")
            lines.append("")
            lines.append("Or get your auth token from:")
            lines.append("  1. Open x.com in browser")
            lines.append("  2. Press F12 → Application → Cookies")
            lines.append("  3. Copy the 'auth_token' value")
            lines.append("")
            return "\n".join(lines)

        lines.append("[green]✓ You're logged in to Twitter[/green]")
        lines.append("")

        # Step 2: Choose automation type
        lines.append("[bold]Step 1: Choose automation type[/bold]")
        lines.append("")
        for i, (atype, template) in enumerate(AUTOMATION_TEMPLATES.items(), 1):
            lines.append(f"  [cyan]{i}[/cyan]. [bold]{template['name']}[/bold] - {template['description']}")
        lines.append("")
        lines.append("Example: [cyan]/twitter-automation create like \"My Auto-Like\" --query \"#python\" --count 5[/cyan]")
        lines.append("")

        # Step 3: Show existing automations
        automations = TwitterAutomationManager.list_automations()
        if automations:
            lines.append("[bold]Your existing automations:[/bold]")
            for a in automations:
                status = "🟢 running" if a.id in TwitterAutomationManager.list_running() else "⚪ stopped"
                lines.append(f"  • {a.name} ({a.automation_type}) - {status}")
            lines.append("")

        lines.append("[dim]Use /twitter-automation create <type> <name> [options] to create one.[/dim]")
        lines.append("[dim]Use /twitter-automation list to see all automations.[/dim]")

        return "\n".join(lines)

    async def _create_automation(self, args: str) -> str:
        """Create an automation from command args."""
        parts = args.split(maxsplit=2) if args else []
        if len(parts) < 2:
            return "[red]Usage: /twitter-automation create <type> <name> [--query X] [--count N] [--interval M] [--actions like,retweet,follow][/red]"

        atype = parts[0]
        name = parts[1]
        params_str = parts[2] if len(parts) > 2 else ""

        if atype not in AUTOMATION_TEMPLATES:
            return f"[red]Unknown type: {atype}. Available: {', '.join(AUTOMATION_TEMPLATES.keys())}[/red]"

        # Parse params
        params = AUTOMATION_TEMPLATES[atype]["params"].copy()

        # Parse --key value pairs
        import re
        for match in re.finditer(r'--(\w+)\s+"([^"]+)"', params_str):
            key, value = match.group(1), match.group(2)
            if key == "count":
                params[key] = int(value)
            elif key == "interval":
                params["interval_minutes"] = int(value)
            elif key == "min_faves":
                params[key] = int(value)
            elif key == "actions":
                params[key] = value.split(",")
            else:
                params[key] = value

        for match in re.finditer(r'--(\w+)\s+(\d+)', params_str):
            key, value = match.group(1), match.group(2)
            if key in ["count", "interval", "min_faves"]:
                if key == "interval":
                    params["interval_minutes"] = int(value)
                else:
                    params[key] = int(value)

        # Create automation
        config = TwitterAutomationManager.create_automation(
            name=name,
            automation_type=atype,
            params=params,
        )

        return (
            f"\n[green]✓ Automation created![/green]\n"
            f"  [bold]Name:[/bold] {config.name}\n"
            f"  [bold]Type:[/bold] {config.automation_type}\n"
            f"  [bold]ID:[/bold] {config.id}\n"
            f"  [bold]Params:[/bold] {json.dumps(params, indent=4)}\n"
            f"\n[dim]Run it: /twitter-automation run {config.id}[/dim]\n"
        )

    def _list_automations(self) -> str:
        """List all automations."""
        automations = TwitterAutomationManager.list_automations()
        running = TwitterAutomationManager.list_running()

        if not automations:
            return "\n[dim]No automations yet. Use /twitter-automation setup to create one.[/dim]\n"

        lines = ["", "[bold cyan]📋 Your Automations[/bold cyan]", ""]
        for a in automations:
            status = "[green]🟢 running[/green]" if a.id in running else "[dim]⚪ stopped[/dim]"
            lines.append(f"  [bold]{a.name}[/bold] ({a.automation_type})")
            lines.append(f"    ID: {a.id}")
            lines.append(f"    Status: {status}")
            lines.append(f"    Runs: {a.run_count} | Last: {a.last_run or 'never'}")
            lines.append(f"    Params: {json.dumps(a.params)}")
            lines.append("")

        return "\n".join(lines)

    async def _run_automation(self, automation_id: str) -> str:
        """Start an automation."""
        if not automation_id:
            return "[red]Usage: /twitter-automation run <id>[/red]"

        try:
            await TwitterAutomationManager.run_automation(automation_id)
            return f"[green]✓ Automation {automation_id} started![/green]\n[dim]Stop it: /twitter-automation stop {automation_id}[/dim]"
        except Exception as e:
            return f"[red]Error: {str(e)}[/red]"

    async def _stop_automation(self, automation_id: str) -> str:
        """Stop an automation."""
        if not automation_id:
            return "[red]Usage: /twitter-automation stop <id>[/red]"

        try:
            stopped = await TwitterAutomationManager.stop_automation(automation_id)
            if stopped:
                return f"[green]✓ Automation {automation_id} stopped.[/green]"
            else:
                return f"[yellow]Automation {automation_id} was not running.[/yellow]"
        except Exception as e:
            return f"[red]Error: {str(e)}[/red]"

    def _stop_all(self) -> str:
        """Stop all automations."""
        count = TwitterAutomationManager.stop_all()
        return f"[green]✓ Stopped {count} automation(s).[/green]"

    def _get_status(self, automation_id: str) -> str:
        """Get automation status."""
        if not automation_id:
            return "[red]Usage: /twitter-automation status <id>[/red]"

        status = TwitterAutomationManager.get_status(automation_id)
        if "error" in status:
            return f"[red]{status['error']}[/red]"

        running = "[green]🟢 RUNNING[/green]" if status["running"] else "[dim]⚪ STOPPED[/dim]"
        lines = [
            "",
            f"[bold]{status['name']}[/bold] ({status['type']})",
            f"  Status: {running}",
            f"  Enabled: {status['enabled']}",
            f"  Runs: {status['run_count']}",
            f"  Last Run: {status['last_run'] or 'never'}",
            f"  Created: {status['created_at']}",
            f"  Params: {json.dumps(status['params'], indent=4)}",
            "",
        ]
        return "\n".join(lines)

    def _delete_automation(self, automation_id: str) -> str:
        """Delete an automation."""
        if not automation_id:
            return "[red]Usage: /twitter-automation delete <id>[/red]"

        if TwitterAutomationManager.delete_automation(automation_id):
            return f"[green]✓ Automation {automation_id} deleted.[/green]"
        return f"[red]Automation {automation_id} not found.[/red]"

    def _show_templates(self) -> str:
        """Show automation templates."""
        lines = ["", "[bold cyan]📝 Automation Templates[/bold cyan]", ""]
        for atype, template in AUTOMATION_TEMPLATES.items():
            lines.append(f"  [bold]{atype}[/bold] - {template['description']}")
            lines.append(f"    Default params: {json.dumps(template['params'])}")
            lines.append("")
        lines.append("[dim]Create one: /twitter-automation create <type> <name> [options][/dim]")
        return "\n".join(lines)

    async def _login(self, args: str) -> str:
        """Login to Twitter."""
        import re
        config = TwitterConfig()

        # Parse --token
        token_match = re.search(r'--token\s+"?(\w+)"?', args)
        if token_match:
            config.auth_token = token_match.group(1)
            config.save()
            return "[green]✓ Logged in with auth token.[/green]"

        # Parse --user and --pass
        user_match = re.search(r'--user\s+"?(\w+)"?', args)
        pass_match = re.search(r'--pass\s+"?([^"]+)"?', args)
        if user_match and pass_match:
            config.username = user_match.group(1)
            config.password = pass_match.group(1)
            config.save()
            return "[green]✓ Logged in with username/password.[/green]"

        return (
            "[yellow]Usage:[/yellow]\n"
            "  [cyan]/twitter-automation login --token YOUR_AUTH_TOKEN[/cyan]\n"
            "  [cyan]/twitter-automation login --user USERNAME --pass PASSWORD[/cyan]\n"
            "\n[dim]Get auth token: x.com → F12 → Application → Cookies → auth_token[/dim]"
        )

    def _logout(self) -> str:
        """Logout from Twitter."""
        config = TwitterConfig()
        config.auth_token = None
        config.username = None
        config.password = None
        config.save()
        return "[green]✓ Logged out. Credentials cleared.[/green]"

    def _help(self) -> str:
        """Show help."""
        return TWITTER_AUTOMATION_SKILL["instructions"]


# Create skill instance
twitter_automation_skill = TwitterAutomationSkill()