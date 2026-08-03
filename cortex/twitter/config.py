import os
import json
import asyncio
from typing import Optional, Dict, Any, List
from pathlib import Path
from datetime import datetime

TWITTER_CONFIG_DIR = Path.home() / ".cortex" / "twitter"
TWITTER_CONFIG_FILE = TWITTER_CONFIG_DIR / "config.json"
AUTOMATIONS_DIR = TWITTER_CONFIG_DIR / "automations"


class TwitterConfig:
    """Manages Twitter authentication and configuration."""

    def __init__(self):
        self.auth_token: Optional[str] = None
        self.username: Optional[str] = None
        self.password: Optional[str] = None
        self.client: str = "web"
        self.endpoint: str = "web"
        self.proxy: Optional[str] = None
        self.transaction_ids: bool = True
        self.email: Optional[str] = None
        self.phone: Optional[str] = None
        self._load()

    def _load(self):
        if TWITTER_CONFIG_FILE.exists():
            try:
                with open(TWITTER_CONFIG_FILE, "r") as f:
                    data = json.load(f)
                self.auth_token = data.get("auth_token")
                self.username = data.get("username")
                self.password = data.get("password")
                self.client = data.get("client", "web")
                self.endpoint = data.get("endpoint", "web")
                self.proxy = data.get("proxy")
                self.transaction_ids = data.get("transaction_ids", True)
                self.email = data.get("email")
                self.phone = data.get("phone")
            except Exception:
                pass

    def save(self):
        TWITTER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        data = {
            "auth_token": self.auth_token,
            "username": self.username,
            "password": self.password,
            "client": self.client,
            "endpoint": self.endpoint,
            "proxy": self.proxy,
            "transaction_ids": self.transaction_ids,
            "email": self.email,
            "phone": self.phone,
        }
        with open(TWITTER_CONFIG_FILE, "w") as f:
            json.dump(data, f, indent=2)

    @property
    def is_authenticated(self) -> bool:
        return bool(self.auth_token or (self.username and self.password))

    def to_login_params(self) -> Dict[str, Any]:
        params: Dict[str, Any] = {}
        if self.auth_token:
            params["auth_token"] = self.auth_token
        elif self.username and self.password:
            params["type"] = "password"
            params["username"] = self.username
            params["password"] = self.password
            if self.email:
                params["email"] = self.email
            if self.phone:
                params["phone"] = self.phone
        if self.client != "web":
            params["client"] = self.client
        if self.endpoint != "web":
            params["endpoint"] = self.endpoint
        if self.proxy:
            params["proxy"] = self.proxy
        params["transaction_ids"] = self.transaction_ids
        return params


class AutomationConfig:
    """Manages automation configurations."""

    def __init__(self, name: str, automation_type: str, params: Dict[str, Any]):
        self.id = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{name.replace(' ', '_')}"
        self.name = name
        self.automation_type = automation_type  # post, like, follow, retweet, search_auto
        self.params = params
        self.enabled = True
        self.created_at = datetime.now().isoformat()
        self.last_run: Optional[str] = None
        self.run_count = 0
        self.errors: List[str] = []

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "automation_type": self.automation_type,
            "params": self.params,
            "enabled": self.enabled,
            "created_at": self.created_at,
            "last_run": self.last_run,
            "run_count": self.run_count,
            "errors": self.errors[-10:],  # Keep last 10 errors
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AutomationConfig":
        config = cls(
            name=data["name"],
            automation_type=data["automation_type"],
            params=data["params"],
        )
        config.id = data["id"]
        config.enabled = data.get("enabled", True)
        config.created_at = data.get("created_at", datetime.now().isoformat())
        config.last_run = data.get("last_run")
        config.run_count = data.get("run_count", 0)
        config.errors = data.get("errors", [])
        return config

    def save(self):
        AUTOMATIONS_DIR.mkdir(parents=True, exist_ok=True)
        filepath = AUTOMATIONS_DIR / f"{self.id}.json"
        with open(filepath, "w") as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def load(cls, automation_id: str) -> Optional["AutomationConfig"]:
        filepath = AUTOMATIONS_DIR / f"{automation_id}.json"
        if filepath.exists():
            with open(filepath, "r") as f:
                return cls.from_dict(json.load(f))
        return None

    @staticmethod
    def list_all() -> List["AutomationConfig"]:
        automations = []
        if AUTOMATIONS_DIR.exists():
            for filepath in AUTOMATIONS_DIR.glob("*.json"):
                try:
                    with open(filepath, "r") as f:
                        automations.append(AutomationConfig.from_dict(json.load(f)))
                except Exception:
                    pass
        return sorted(automations, key=lambda a: a.created_at, reverse=True)

    @staticmethod
    def delete(automation_id: str) -> bool:
        filepath = AUTOMATIONS_DIR / f"{automation_id}.json"
        if filepath.exists():
            filepath.unlink()
            return True
        return False