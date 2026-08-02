from pathlib import Path
from cortex.tools.base import registry, ToolResult

@registry.register(
    name="patch_file",
    description="Surgically replace target_content with replacement_content inside a target file.",
    parameters={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to the file to patch."
            },
            "target_content": {
                "type": "string",
                "description": "Exact text chunk to find and replace."
            },
            "replacement_content": {
                "type": "string",
                "description": "New replacement content."
            }
        },
        "required": ["path", "target_content", "replacement_content"]
    },
    is_dangerous=True
)
def patch_file(path: str, target_content: str, replacement_content: str) -> ToolResult:
    try:
        file_path = Path(path).resolve()
        if not file_path.exists():
            return ToolResult(success=False, output="", error=f"File not found: {path}")

        content = file_path.read_text(encoding="utf-8")
        if target_content not in content:
            return ToolResult(
                success=False,
                output="",
                error=f"Target content snippet not found in {path}. Make sure exact indentation and string match."
            )

        new_content = content.replace(target_content, replacement_content, 1)
        file_path.write_text(new_content, encoding="utf-8")

        return ToolResult(success=True, output=f"Successfully patched {path}!")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
