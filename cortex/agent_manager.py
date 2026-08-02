import os
import json
import subprocess
import shutil
import uuid
import time
import atexit
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from cortex.config import CONFIG_DIR
from cortex.ui.display import console, print_success, print_error
from rich.panel import Panel
from rich.table import Table
from rich import box

AGENT_MANAGER_FILE = CONFIG_DIR / "agent-manager.json"
WORKTREES_DIR = CONFIG_DIR / "worktrees"


@dataclass
class WorktreeSession:
    id: str
    name: str
    branch: str
    path: str
    state: str  # idle, busy, retry, offline, waiting
    created_at: str
    last_active: str
    model: Optional[str] = None
    variant: Optional[str] = None


class AgentManager:
    def __init__(self):
        self.sessions: Dict[str, WorktreeSession] = {}
        self.root_dir = Path.cwd()
        self._load_state()
        atexit.register(self._save_state)

    def _load_state(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        WORKTREES_DIR.mkdir(parents=True, exist_ok=True)
        if AGENT_MANAGER_FILE.exists():
            try:
                with open(AGENT_MANAGER_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.sessions = {
                        k: WorktreeSession(**v) for k, v in data.get("sessions", {}).items()
                    }
            except Exception:
                self.sessions = {}

    def _save_state(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        data = {
            "sessions": {k: asdict(v) for k, v in self.sessions.items()},
            "last_updated": time.strftime("%Y-%m-%d %H:%M:%S")
        }
        with open(AGENT_MANAGER_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def create_worktree(self, name: str = None, branch: str = None, model: str = None, variant: str = None) -> WorktreeSession:
        """Create a new isolated git worktree session."""
        session_id = str(uuid.uuid4())[:8]
        if not name:
            name = f"agent-{session_id}"
        if not branch:
            branch = f"agent/{name}-{int(time.time())}"

        worktree_path = WORKTREES_DIR / name

        # Check if worktree already exists
        if worktree_path.exists():
            raise ValueError(f"Worktree '{name}' already exists at {worktree_path}")

        # Create git worktree
        try:
            cmd = ["git", "worktree", "add", "-b", branch, str(worktree_path)]
            result = subprocess.run(cmd, capture_output=True, text=True, cwd=self.root_dir)
            if result.returncode != 0:
                # Try without -b if branch exists
                cmd = ["git", "worktree", "add", str(worktree_path), branch]
                result = subprocess.run(cmd, capture_output=True, text=True, cwd=self.root_dir)
                if result.returncode != 0:
                    raise RuntimeError(f"Git worktree failed: {result.stderr}")
        except FileNotFoundError:
            raise RuntimeError("Git is not installed or not in PATH")

        session = WorktreeSession(
            id=session_id,
            name=name,
            branch=branch,
            path=str(worktree_path),
            state="idle",
            created_at=time.strftime("%Y-%m-%d %H:%M:%S"),
            last_active=time.strftime("%Y-%m-%d %H:%M:%S"),
            model=model,
            variant=variant
        )
        self.sessions[session_id] = session
        self._save_state()
        return session

    def list_worktrees(self) -> List[WorktreeSession]:
        """List all worktree sessions."""
        return list(self.sessions.values())

    def get_worktree(self, session_id: str) -> Optional[WorktreeSession]:
        """Get a specific worktree session."""
        return self.sessions.get(session_id)

    def start_worktree(self, session_id: str) -> bool:
        """Mark a worktree as busy/active."""
        if session_id not in self.sessions:
            return False
        self.sessions[session_id].state = "busy"
        self.sessions[session_id].last_active = time.strftime("%Y-%m-%d %H:%M:%S")
        self._save_state()
        return True

    def stop_worktree(self, session_id: str) -> bool:
        """Mark a worktree as idle."""
        if session_id not in self.sessions:
            return False
        self.sessions[session_id].state = "idle"
        self.sessions[session_id].last_active = time.strftime("%Y-%m-%d %H:%M:%S")
        self._save_state()
        return True

    def remove_worktree(self, session_id: str) -> bool:
        """Remove a worktree and its git worktree."""
        if session_id not in self.sessions:
            return False
        session = self.sessions[session_id]

        # Remove git worktree
        try:
            subprocess.run(
                ["git", "worktree", "remove", "--force", session.path],
                capture_output=True, text=True, cwd=self.root_dir
            )
        except Exception:
            pass

        # Remove directory
        worktree_path = Path(session.path)
        if worktree_path.exists():
            shutil.rmtree(worktree_path, ignore_errors=True)

        del self.sessions[session_id]
        self._save_state()
        return True

    def merge_worktree(self, session_id: str, target_branch: str = None) -> bool:
        """Merge a worktree branch back to main/target."""
        if session_id not in self.sessions:
            return False
        session = self.sessions[session_id]

        if not target_branch:
            target_branch = "main"

        try:
            # Merge the worktree branch into target
            cmd = ["git", "merge", session.branch, "--no-edit"]
            result = subprocess.run(cmd, capture_output=True, text=True, cwd=self.root_dir)
            if result.returncode != 0:
                raise RuntimeError(f"Merge failed: {result.stderr}")
            return True
        except Exception as e:
            raise RuntimeError(f"Merge failed: {e}")

    def prune_orphaned(self) -> int:
        """Remove worktrees that no longer exist on disk."""
        removed = 0
        to_remove = []
        for sid, session in self.sessions.items():
            if not Path(session.path).exists():
                to_remove.append(sid)
                removed += 1
        for sid in to_remove:
            del self.sessions[sid]
        self._save_state()
        return removed

    def get_status(self) -> Dict[str, Any]:
        """Get overall agent manager status."""
        states = {"idle": 0, "busy": 0, "retry": 0, "offline": 0, "waiting": 0}
        for s in self.sessions.values():
            states[s.state] = states.get(s.state, 0) + 1
        return {
            "total_sessions": len(self.sessions),
            "states": states,
            "worktrees_dir": str(WORKTREES_DIR),
            "config_file": str(AGENT_MANAGER_FILE)
        }


agent_manager = AgentManager()


def print_worktree_table(sessions: List[WorktreeSession]):
    table = Table(title="🔧 Agent Manager - Worktree Sessions", border_style="cyan", box=box.ROUNDED)
    table.add_column("ID", style="dim")
    table.add_column("Name", style="bold white")
    table.add_column("Branch", style="cyan")
    table.add_column("State", style="green")
    table.add_column("Created", style="dim")
    table.add_column("Model", style="yellow")
    for s in sessions:
        table.add_row(
            s.id[:6],
            s.name,
            s.branch,
            s.state.upper(),
            s.created_at,
            s.model or "-"
        )
    console.print(table)