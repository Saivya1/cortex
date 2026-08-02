import os
import glob
from pathlib import Path
from cortex.tools.base import registry, ToolResult

@registry.register(
    name="read_file",
    description="Read the text content of a file at the specified path.",
    parameters={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to the file to read."
            },
            "max_lines": {
                "type": "integer",
                "description": "Maximum lines to read (default 500)."
            }
        },
        "required": ["path"]
    },
    is_dangerous=False
)
def read_file(path: str, max_lines: int = 500) -> ToolResult:
    try:
        file_path = Path(path).resolve()
        if not file_path.exists():
            return ToolResult(success=False, output="", error=f"File not found: {path}")
        if not file_path.is_file():
            return ToolResult(success=False, output="", error=f"Path is not a file: {path}")
            
        lines = []
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            for i, line in enumerate(f):
                if i >= max_lines:
                    lines.append(f"\n... [Truncated after {max_lines} lines]")
                    break
                lines.append(line)
                
        return ToolResult(success=True, output="".join(lines))
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))

@registry.register(
    name="write_file",
    description="Write text content to a file. Overwrites or creates the file.",
    parameters={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to the file to write."
            },
            "content": {
                "type": "string",
                "description": "Text content to write into the file."
            }
        },
        "required": ["path", "content"]
    },
    is_dangerous=True
)
def write_file(path: str, content: str) -> ToolResult:
    try:
        file_path = Path(path).resolve()
        file_path.parent.mkdir(parents=True, exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
        return ToolResult(success=True, output=f"Successfully wrote {len(content)} characters to {path}")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))

@registry.register(
    name="list_directory",
    description="List files and folders in a given directory.",
    parameters={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Directory path to list. Defaults to '.' (current directory)."
            }
        },
        "required": []
    },
    is_dangerous=False
)
def list_directory(path: str = ".") -> ToolResult:
    try:
        dir_path = Path(path).resolve()
        if not dir_path.exists():
            return ToolResult(success=False, output="", error=f"Directory not found: {path}")
        if not dir_path.is_dir():
            return ToolResult(success=False, output="", error=f"Path is not a directory: {path}")
            
        items = []
        for entry in sorted(dir_path.iterdir()):
            prefix = "[DIR] " if entry.is_dir() else "[FILE]"
            size = f" ({entry.stat().st_size} B)" if entry.is_file() else ""
            items.append(f"{prefix} {entry.name}{size}")
            
        output = f"Contents of {dir_path}:\n" + "\n".join(items) if items else f"Directory {dir_path} is empty."
        return ToolResult(success=True, output=output)
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))

@registry.register(
    name="find_files",
    description="Find files matching a glob pattern (e.g. *.py, **/*.json).",
    parameters={
        "type": "object",
        "properties": {
            "pattern": {
                "type": "string",
                "description": "Glob pattern to search for."
            },
            "root_dir": {
                "type": "string",
                "description": "Root directory to search in. Defaults to '.'."
            }
        },
        "required": ["pattern"]
    },
    is_dangerous=False
)
def find_files(pattern: str, root_dir: str = ".") -> ToolResult:
    try:
        search_path = Path(root_dir).resolve() / pattern
        matches = glob.glob(str(search_path), recursive=True)
        results = [str(Path(m).relative_to(Path(root_dir).resolve())) for m in matches[:100]]
        
        output = "\n".join(results) if results else f"No files found matching pattern: {pattern}"
        if len(matches) > 100:
            output += f"\n... [Showing first 100 of {len(matches)} matches]"
        return ToolResult(success=True, output=output)
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
