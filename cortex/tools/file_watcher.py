import asyncio
import threading
import time
import hashlib
from pathlib import Path
from typing import Dict, Any, Callable, Optional, List, Set
from dataclasses import dataclass, field
from cortex.tools.base import registry, ToolResult


@dataclass
class WatchConfig:
    paths: List[str] = field(default_factory=list)
    patterns: List[str] = field(default_factory=lambda: ["*.py", "*.js", "*.ts", "*.json", "*.md"])
    ignore_patterns: List[str] = field(default_factory=lambda: ["__pycache__", ".git", "node_modules", "*.pyc", ".venv", "venv"])
    debounce_ms: int = 500
    recursive: bool = True


class FileWatcher:
    def __init__(self):
        self.watches: Dict[str, WatchConfig] = {}
        self.callbacks: Dict[str, List[Callable]] = {}
        self.file_hashes: Dict[str, str] = {}
        self.running = False
        self.thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

    def _should_watch(self, path: Path, config: WatchConfig) -> bool:
        path_str = str(path)
        
        # Check ignore patterns
        for ignore in config.ignore_patterns:
            if ignore in path_str:
                return False
        
        # Check patterns
        if config.patterns:
            import fnmatch
            for pattern in config.patterns:
                if fnmatch.fnmatch(path.name, pattern):
                    return True
            return False
        
        return True

    def _get_file_hash(self, path: Path) -> str:
        try:
            return hashlib.md5(path.read_bytes()).hexdigest()
        except Exception:
            return ""

    def _scan_directory(self, watch_id: str, config: WatchConfig):
        for path_str in config.paths:
            root = Path(path_str).resolve()
            if not root.exists():
                continue
            
            if root.is_file():
                if self._should_watch(root, config):
                    self._check_file(watch_id, root)
            else:
                for file_path in root.rglob("*") if config.recursive else root.glob("*"):
                    if file_path.is_file() and self._should_watch(file_path, config):
                        self._check_file(watch_id, file_path)

    def _check_file(self, watch_id: str, path: Path):
        current_hash = self._get_file_hash(path)
        path_str = str(path)
        
        if path_str not in self.file_hashes:
            self.file_hashes[path_str] = current_hash
            return
        
        if self.file_hashes[path_str] != current_hash:
            self.file_hashes[path_str] = current_hash
            self._trigger_callbacks(watch_id, "changed", path_str)
    
    def _trigger_callbacks(self, watch_id: str, event_type: str, path: str):
        if watch_id in self.callbacks:
            for callback in self.callbacks[watch_id]:
                try:
                    callback(event_type, path)
                except Exception:
                    pass

    def start(self, watch_id: str, config: WatchConfig):
        with self._lock:
            if watch_id in self.watches:
                return False
            self.watches[watch_id] = config
            self.callbacks[watch_id] = []
            
            # Initial scan
            self._scan_directory(watch_id, config)
            
            if not self.running:
                self.running = True
                self.thread = threading.Thread(target=self._run_loop, daemon=True)
                self.thread.start()
            return True

    def stop(self, watch_id: str) -> bool:
        with self._lock:
            if watch_id not in self.watches:
                return False
            del self.watches[watch_id]
            del self.callbacks[watch_id]
            if not self.watches:
                self.running = False
            return True

    def on_change(self, watch_id: str, callback: Callable):
        if watch_id in self.callbacks:
            self.callbacks[watch_id].append(callback)

    def _run_loop(self):
        while self.running:
            with self._lock:
                watches_copy = dict(self.watches)
            
            for watch_id, config in watches_copy.items():
                self._scan_directory(watch_id, config)
            
            time.sleep(config.debounce_ms / 1000.0)

    def list_watches(self) -> Dict[str, Any]:
        return {k: {"paths": v.paths, "patterns": v.patterns, "debounce_ms": v.debounce_ms} 
                for k, v in self.watches.items()}


file_watcher = FileWatcher()


def _default_callback(event_type: str, path: str):
    print(f"[FileWatcher] {event_type}: {path}")


@registry.register(
    name="watch_files",
    description="Start watching files/directories for changes with hot-reload capability.",
    parameters={
        "type": "object",
        "properties": {
            "watch_id": {"type": "string", "description": "Unique identifier for this watch."},
            "paths": {"type": "array", "items": {"type": "string"}, "description": "Paths to watch (files or directories)."},
            "patterns": {"type": "array", "items": {"type": "string"}, "description": "File patterns to watch (default: *.py, *.js, *.ts, *.json, *.md)."},
            "ignore_patterns": {"type": "array", "items": {"type": "string"}, "description": "Patterns to ignore."},
            "debounce_ms": {"type": "integer", "description": "Debounce time in milliseconds (default 500)."},
            "recursive": {"type": "boolean", "description": "Watch recursively (default true)."}
        },
        "required": ["watch_id", "paths"]
    },
    is_dangerous=False
)
def watch_files(watch_id: str, paths: List[str], patterns: List[str] = None, 
                ignore_patterns: List[str] = None, debounce_ms: int = 500, recursive: bool = True) -> ToolResult:
    try:
        config = WatchConfig(
            paths=paths,
            patterns=patterns or ["*.py", "*.js", "*.ts", "*.json", "*.md"],
            ignore_patterns=ignore_patterns or ["__pycache__", ".git", "node_modules", "*.pyc", ".venv", "venv"],
            debounce_ms=debounce_ms,
            recursive=recursive
        )
        
        if file_watcher.start(watch_id, config):
            file_watcher.on_change(watch_id, _default_callback)
            return ToolResult(success=True, output=f"Started watching {len(paths)} path(s) as '{watch_id}'")
        else:
            return ToolResult(success=False, output="", error=f"Watch '{watch_id}' already exists")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="stop_watch",
    description="Stop a file watcher.",
    parameters={
        "type": "object",
        "properties": {
            "watch_id": {"type": "string", "description": "Watch ID to stop."}
        },
        "required": ["watch_id"]
    },
    is_dangerous=False
)
def stop_watch(watch_id: str) -> ToolResult:
    try:
        if file_watcher.stop(watch_id):
            return ToolResult(success=True, output=f"Stopped watch '{watch_id}'")
        return ToolResult(success=False, output="", error=f"Watch '{watch_id}' not found")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="list_watches",
    description="List all active file watchers.",
    parameters={"type": "object", "properties": {}, "required": []},
    is_dangerous=False
)
def list_watches() -> ToolResult:
    try:
        watches = file_watcher.list_watches()
        if not watches:
            return ToolResult(success=True, output="No active file watchers")
        
        lines = ["👁 Active File Watchers:"]
        for wid, config in watches.items():
            lines.append(f"  • {wid}: {config['paths']} (patterns: {config['patterns']}, debounce: {config['debounce_ms']}ms)")
        return ToolResult(success=True, output="\n".join(lines))
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="watch_and_run",
    description="Watch files and execute a command when changes detected (like nodemon).",
    parameters={
        "type": "object",
        "properties": {
            "watch_id": {"type": "string", "description": "Watch ID."},
            "paths": {"type": "array", "items": {"type": "string"}, "description": "Paths to watch."},
            "command": {"type": "string", "description": "Command to run on change."},
            "patterns": {"type": "array", "items": {"type": "string"}, "description": "File patterns (default: *.py)."},
            "debounce_ms": {"type": "integer", "description": "Debounce in ms (default 1000)."}
        },
        "required": ["watch_id", "paths", "command"]
    },
    is_dangerous=True
)
def watch_and_run(watch_id: str, paths: List[str], command: str, 
                  patterns: List[str] = None, debounce_ms: int = 1000) -> ToolResult:
    import subprocess
    
    def run_command(event_type: str, path: str):
        print(f"\n[Watcher] {event_type}: {path}")
        print(f"[Watcher] Running: {command}")
        try:
            result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=60)
            if result.stdout:
                print(f"[stdout]\n{result.stdout}")
            if result.stderr:
                print(f"[stderr]\n{result.stderr}")
            print(f"[exit code: {result.returncode}]")
        except subprocess.TimeoutExpired:
            print("[Watcher] Command timed out")
        except Exception as e:
            print(f"[Watcher] Error: {e}")
    
    try:
        config = WatchConfig(
            paths=paths,
            patterns=patterns or ["*.py"],
            debounce_ms=debounce_ms
        )
        
        if file_watcher.start(watch_id, config):
            file_watcher.on_change(watch_id, run_command)
            return ToolResult(success=True, output=f"Started watch-and-run '{watch_id}': {command}")
        else:
            return ToolResult(success=False, output="", error=f"Watch '{watch_id}' already exists")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))