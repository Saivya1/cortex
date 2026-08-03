import difflib
from pathlib import Path
from typing import List, Dict, Any, Optional
from cortex.tools.base import registry, ToolResult


def generate_unified_diff(old_content: str, new_content: str, filepath: str) -> str:
    """Generate a unified diff between old and new content."""
    old_lines = old_content.splitlines(keepends=True)
    new_lines = new_content.splitlines(keepends=True)
    
    diff = difflib.unified_diff(
        old_lines, new_lines,
        fromfile=f"a/{filepath}",
        tofile=f"b/{filepath}",
        lineterm=""
    )
    return "".join(diff)


def apply_patch(content: str, patch: str) -> str:
    """Apply a unified diff patch to content."""
    lines = content.splitlines(keepends=True)
    patch_lines = patch.splitlines(keepends=True)
    
    # Parse unified diff
    i = 0
    while i < len(patch_lines):
        line = patch_lines[i]
        if line.startswith("@@"):
            # Parse hunk header: @@ -old_start,old_count +new_start,new_count @@
            import re
            match = re.match(r"@@ -(\d+),?(\d*) \+(\d+),?(\d*) @@", line)
            if not match:
                i += 1
                continue
            
            old_start = int(match.group(1)) - 1
            old_count = int(match.group(2)) if match.group(2) else 1
            new_start = int(match.group(3)) - 1
            new_count = int(match.group(4)) if match.group(4) else 1
            
            i += 1
            new_hunk_lines = []
            
            while i < len(patch_lines) and not patch_lines[i].startswith("@@"):
                patch_line = patch_lines[i]
                if patch_line.startswith("+"):
                    new_hunk_lines.append(patch_line[1:] + "\n")
                elif patch_line.startswith("-"):
                    # Skip deleted lines (they're removed)
                    pass
                elif patch_line.startswith(" "):
                    new_hunk_lines.append(patch_line[1:] + "\n")
                i += 1
            
            # Replace the old lines with new lines
            lines[old_start:old_start + old_count] = new_hunk_lines
        else:
            i += 1
    
    return "".join(lines)


@registry.register(
    name="edit_file",
    description="Apply a diff-based edit to a file. Shows unified diff preview before applying. Use old_str/new_str format for simple edits or provide a full unified diff.",
    parameters={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Path to file to edit."},
            "old_str": {"type": "string", "description": "Exact string to replace (for simple edits)."},
            "new_str": {"type": "string", "description": "New string to replace with (for simple edits)."},
            "diff": {"type": "string", "description": "Full unified diff to apply (advanced)."},
            "preview_only": {"type": "boolean", "description": "Only show diff preview, don't apply (default false)."}
        },
        "required": ["path"]
    },
    is_dangerous=True
)
def edit_file(path: str, old_str: str = "", new_str: str = "", diff: str = "", preview_only: bool = False) -> ToolResult:
    try:
        file_path = Path(path).resolve()
        if not file_path.exists():
            return ToolResult(success=False, output="", error=f"File not found: {path}")

        old_content = file_path.read_text(encoding="utf-8")
        
        if diff:
            # Apply full unified diff
            new_content = apply_patch(old_content, diff)
            diff_output = diff
        elif old_str or new_str:
            # Simple string replacement
            if old_str not in old_content:
                return ToolResult(success=False, output="", error=f"String not found in file: {old_str[:50]}...")
            new_content = old_content.replace(old_str, new_str, 1)
            diff_output = generate_unified_diff(old_content, new_content, file_path.name)
        else:
            return ToolResult(success=False, output="", error="Provide either old_str/new_str or diff parameter")

        if preview_only:
            return ToolResult(
                success=True, 
                output=f"🔍 Diff Preview for {file_path.name}:\n```diff\n{diff_output}```"
            )

        # Apply the change
        file_path.write_text(new_content, encoding="utf-8")
        
        return ToolResult(
            success=True, 
            output=f"✅ Applied edit to {file_path.name}\n```diff\n{diff_output}```"
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="view_file",
    description="View file content with line numbers and optional range.",
    parameters={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Path to file to view."},
            "start_line": {"type": "integer", "description": "Start line number (1-indexed, default 1)."},
            "end_line": {"type": "integer", "description": "End line number (inclusive, default all)."}
        },
        "required": ["path"]
    },
    is_dangerous=False
)
def view_file(path: str, start_line: int = 1, end_line: int = 0) -> ToolResult:
    try:
        file_path = Path(path).resolve()
        if not file_path.exists():
            return ToolResult(success=False, output="", error=f"File not found: {path}")

        content = file_path.read_text(encoding="utf-8")
        lines = content.splitlines()
        
        if end_line == 0 or end_line > len(lines):
            end_line = len(lines)
        
        start_idx = max(0, start_line - 1)
        end_idx = min(len(lines), end_line)
        
        output_lines = [f"📄 {file_path.name} (lines {start_idx+1}-{end_idx} of {len(lines)})"]
        output_lines.append("```")
        for i in range(start_idx, end_idx):
            output_lines.append(f"{i+1:4}: {lines[i]}")
        output_lines.append("```")
        
        return ToolResult(success=True, output="\n".join(output_lines))
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="search_replace",
    description="Search and replace multiple occurrences in a file with preview.",
    parameters={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Path to file."},
            "search": {"type": "string", "description": "Text to search for."},
            "replace": {"type": "string", "description": "Text to replace with."},
            "max_replacements": {"type": "integer", "description": "Max replacements (0 = all)."},
            "preview_only": {"type": "boolean", "description": "Only preview changes (default true)."}
        },
        "required": ["path", "search", "replace"]
    },
    is_dangerous=True
)
def search_replace(path: str, search: str, replace: str, max_replacements: int = 0, preview_only: bool = True) -> ToolResult:
    try:
        file_path = Path(path).resolve()
        if not file_path.exists():
            return ToolResult(success=False, output="", error=f"File not found: {path}")

        old_content = file_path.read_text(encoding="utf-8")
        
        if search not in old_content:
            return ToolResult(success=False, output="", error=f"Search string not found: {search[:50]}...")

        count = old_content.count(search)
        if max_replacements > 0:
            count = min(count, max_replacements)
        
        new_content = old_content.replace(search, replace, max_replacements if max_replacements > 0 else -1)
        diff_output = generate_unified_diff(old_content, new_content, file_path.name)

        if preview_only:
            return ToolResult(
                success=True, 
                output=f"🔍 Preview: {count} replacement(s) in {file_path.name}\n```diff\n{diff_output}```"
            )

        file_path.write_text(new_content, encoding="utf-8")
        return ToolResult(
            success=True, 
            output=f"✅ Applied {count} replacement(s) to {file_path.name}\n```diff\n{diff_output}```"
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))