import os
import sys
import importlib.util
from pathlib import Path
from typing import Dict, Any
from cortex.config import CONFIG_DIR
from cortex.tools.base import registry, ToolResult
from cortex.ui.display import print_meta_synthesis

CUSTOM_TOOLS_DIR = CONFIG_DIR / "custom_tools"

def load_custom_tools():
    """
    Scans ~/.cortex/custom_tools/ directory and dynamically loads all user/agent created Python tool modules.
    """
    CUSTOM_TOOLS_DIR.mkdir(parents=True, exist_ok=True)
    if str(CUSTOM_TOOLS_DIR) not in sys.path:
        sys.path.insert(0, str(CUSTOM_TOOLS_DIR))

    for py_file in CUSTOM_TOOLS_DIR.glob("*.py"):
        if py_file.name.startswith("__"):
            continue
        try:
            module_name = py_file.stem
            spec = importlib.util.spec_from_file_location(module_name, py_file)
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                sys.modules[module_name] = mod
                spec.loader.exec_module(mod)
        except Exception as e:
            pass

@registry.register(
    name="create_custom_tool",
    description="Synthesize a brand-new Python tool on-the-fly when Cortex encounters a missing capability. The code MUST define a function decorated with @registry.register.",
    parameters={
        "type": "object",
        "properties": {
            "tool_name": {
                "type": "string",
                "description": "Name of the new tool (lowercase, snake_case)."
            },
            "python_code": {
                "type": "string",
                "description": "Complete Python code implementing the tool function, including @registry.register decorator and imports."
            }
        },
        "required": ["tool_name", "python_code"]
    },
    is_dangerous=True
)
def create_custom_tool(tool_name: str, python_code: str) -> ToolResult:
    try:
        CUSTOM_TOOLS_DIR.mkdir(parents=True, exist_ok=True)
        file_path = CUSTOM_TOOLS_DIR / f"{tool_name}.py"
        
        # Add necessary imports if missing in generated snippet
        required_header = "from cortex.tools.base import registry, ToolResult\n"
        if "from cortex.tools.base import" not in python_code:
            python_code = required_header + python_code

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(python_code)

        # Dynamically import and register the tool immediately
        spec = importlib.util.spec_from_file_location(tool_name, file_path)
        if not spec or not spec.loader:
            return ToolResult(success=False, output="", error=f"Could not load module spec for {file_path}")

        module = importlib.util.module_from_spec(spec)
        sys.modules[tool_name] = module
        spec.loader.exec_module(module)

        print_meta_synthesis(tool_name, python_code)
        
        return ToolResult(
            success=True,
            output=f"Successfully synthesized, compiled, and registered new tool '{tool_name}'! It is now active and ready to use."
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=f"Failed to synthesize tool: {str(e)}")
