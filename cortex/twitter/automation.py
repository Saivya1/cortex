import json
import asyncio
from typing import Optional, List, Dict, Any
from datetime import datetime
from cortex.twitter.config import AutomationConfig, AUTOMATIONS_DIR
from cortex.twitter.client import TwitterClient, AutomationRunner

# Global runner instance
_runner = AutomationRunner()
_running_automations: Dict[str, asyncio.Task] = {}


class TwitterAutomationManager:
    """Manages Twitter automations - create, list, run, stop."""

    @staticmethod
    async def create_automation(
        name: str,
        automation_type: str,
        params: Dict[str, Any],
    ) -> AutomationConfig:
        """Create a new automation config."""
        config = AutomationConfig(name=name, automation_type=automation_type, params=params)
        config.save()
        return config

    @staticmethod
    def list_automations() -> List[AutomationConfig]:
        """List all automations."""
        return AutomationConfig.list_all()

    @staticmethod
    def get_automation(automation_id: str) -> Optional[AutomationConfig]:
        """Get automation by ID."""
        return AutomationConfig.load(automation_id)

    @staticmethod
    async def run_automation(automation_id: str) -> str:
        """Start running an automation."""
        automation = AutomationConfig.load(automation_id)
        if not automation:
            raise ValueError(f"Automation {automation_id} not found")

        if automation_id in _running_automations:
            raise ValueError(f"Automation {automation_id} is already running")

        client = TwitterClient()
        if not client.config.is_authenticated:
            raise RuntimeError("Twitter not configured. Run: cortex twitter login")
        await client.login()

        runner = AutomationRunner()
        runner._client = client
        runner._running = True

        task = asyncio.create_task(runner._run_automation(automation))
        _running_automations[automation_id] = task
        return automation_id

    @staticmethod
    async def stop_automation(automation_id: str) -> bool:
        """Stop a running automation."""
        if automation_id in _running_automations:
            task = _running_automations[automation_id]
            task.cancel()
            del _running_automations[automation_id]
            return True
        return False

    @staticmethod
    def stop_all() -> int:
        """Stop all running automations."""
        count = len(_running_automations)
        for aid, task in list(_running_automations.items()):
            task.cancel()
        _running_automations.clear()
        return count

    @staticmethod
    def list_running() -> List[str]:
        """List running automation IDs."""
        return list(_running_automations.keys())

    @staticmethod
    def delete_automation(automation_id: str) -> bool:
        """Delete an automation."""
        # Stop if running
        TwitterAutomationManager.stop_automation(automation_id)
        return AutomationConfig.delete(automation_id)

    @staticmethod
    def get_status(automation_id: str) -> Dict[str, Any]:
        """Get automation status."""
        automation = AutomationConfig.load(automation_id)
        if not automation:
            return {"error": "Not found"}
        return {
            "id": automation.id,
            "name": automation.name,
            "type": automation.automation_type,
            "enabled": automation.enabled,
            "running": automation_id in _running_automations,
            "run_count": automation.run_count,
            "last_run": automation.last_run,
            "created_at": automation.created_at,
            "params": automation.params,
        }


# Automation Templates
AUTOMATION_TEMPLATES = {
    "post": {
        "name": "Auto Post",
        "description": "Automatically post tweets from a list",
        "params": {
            "tweets": ["Tweet 1", "Tweet 2", "Tweet 3"],
            "interval_minutes": 60,
        },
    },
    "like": {
        "name": "Auto Like",
        "description": "Automatically like tweets matching a search query",
        "params": {
            "query": "#python",
            "count": 5,
            "interval_minutes": 30,
        },
    },
    "follow": {
        "name": "Auto Follow",
        "description": "Automatically follow users from search results",
        "params": {
            "query": "python developer",
            "count": 5,
            "interval_minutes": 60,
        },
    },
    "retweet": {
        "name": "Auto Retweet",
        "description": "Automatically retweet tweets matching criteria",
        "params": {
            "query": "#opensource",
            "min_faves": 10,
            "count": 3,
            "interval_minutes": 120,
        },
    },
    "search_auto": {
        "name": "Smart Auto",
        "description": "Like + Retweet + Follow based on search",
        "params": {
            "query": "#buildinpublic",
            "actions": ["like", "retweet", "follow"],
            "count": 5,
            "interval_minutes": 60,
        },
    },
}