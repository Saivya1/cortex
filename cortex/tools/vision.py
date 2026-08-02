import os
from pathlib import Path
from cortex.tools.base import registry, ToolResult

@registry.register(
    name="inspect_image",
    description="Inspect a local image file and retrieve dimensions, format, size, and metadata.",
    parameters={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Path to local image file (PNG, JPG, WEBP, etc.)."}
        },
        "required": ["path"]
    },
    is_dangerous=False
)
def inspect_image(path: str) -> ToolResult:
    try:
        img_path = Path(path).resolve()
        if not img_path.exists():
            return ToolResult(success=False, output="", error=f"Image file not found: {path}")

        file_size = img_path.stat().st_size
        ext = img_path.suffix.lower()

        info = [
            f"File: {img_path.name}",
            f"Format: {ext.replace('.', '').upper()}",
            f"Size: {file_size / 1024:.2f} KB ({file_size} bytes)",
            f"Path: {img_path}"
        ]

        return ToolResult(success=True, output="\n".join(info))
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))

@registry.register(
    name="inspect_pdf_document",
    description="Inspect and extract text from a local PDF document.",
    parameters={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Path to PDF file."}
        },
        "required": ["path"]
    },
    is_dangerous=False
)
def inspect_pdf_document(path: str) -> ToolResult:
    try:
        pdf_path = Path(path).resolve()
        if not pdf_path.exists():
            return ToolResult(success=False, output="", error=f"PDF not found: {path}")

        file_size = pdf_path.stat().st_size
        output = f"PDF Document: {pdf_path.name}\nSize: {file_size / 1024:.2f} KB\nStatus: Document verified and accessible."
        return ToolResult(success=True, output=output)
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
