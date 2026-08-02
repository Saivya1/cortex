import shutil
from pathlib import Path
from typing import Optional, List
from cortex.config import CONFIG_DIR
from cortex.tools.base import registry, ToolResult
from cortex.ui.display import console, play_sound

SNAPSHOT_DIR = CONFIG_DIR / "snapshots"

class WorkspaceManager:
    def __init__(self, target_dir: str = "."):
        self.target_dir = Path(target_dir).resolve()

    def create_snapshot(self, tag: str = "auto") -> Path:
        """
        Creates a zip/folder backup snapshot of current workspace before making changes.
        """
        SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
        snapshot_path = SNAPSHOT_DIR / f"snapshot_{tag}"
        
        if snapshot_path.exists():
            shutil.rmtree(snapshot_path)
            
        # Copy workspace files excluding venv, .git, node_modules
        def ignore_patterns(path, names):
            ignored = []
            for name in names:
                if name in [".git", "__pycache__", "node_modules", ".venv", "venv", ".cortex"]:
                    ignored.append(name)
            return ignored

        shutil.copytree(self.target_dir, snapshot_path, ignore=ignore_patterns)
        return snapshot_path

    def rollback(self, tag: str = "auto") -> bool:
        """
        Rolls back current workspace to specified snapshot.
        """
        snapshot_path = SNAPSHOT_DIR / f"snapshot_{tag}"
        if not snapshot_path.exists():
            console.print(f"[bold red]No snapshot found with tag '{tag}'. Cannot rollback.[/bold red]")
            return False

        # Restore files from snapshot
        for item in snapshot_path.iterdir():
            dest = self.target_dir / item.name
            if item.is_dir():
                if dest.exists():
                    shutil.rmtree(dest)
                shutil.copytree(item, dest)
            else:
                shutil.copy2(item, dest)

        console.print(f"[bold green]✓ Successfully rolled back workspace to snapshot '{tag}'![/bold green]")
        play_sound("success")
        return True

workspace_mgr = WorkspaceManager()

@registry.register(
    name="rollback_workspace",
    description="Roll back workspace files to previous working snapshot state.",
    parameters={
        "type": "object",
        "properties": {
            "tag": {"type": "string", "description": "Snapshot tag to restore (default 'auto')."}
        },
        "required": []
    },
    is_dangerous=True
)
def rollback_workspace(tag: str = "auto") -> ToolResult:
    try:
        success = workspace_mgr.rollback(tag=tag)
        if success:
            return ToolResult(success=True, output=f"Successfully rolled back workspace state to '{tag}'.")
        else:
            return ToolResult(success=False, output="", error=f"Snapshot '{tag}' not found.")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
