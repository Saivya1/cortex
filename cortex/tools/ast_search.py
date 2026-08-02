import os
import ast
import re
from pathlib import Path
from typing import List, Dict, Any
from cortex.tools.base import registry, ToolResult

@registry.register(
    name="list_classes_and_functions",
    description="Parse a source code file using AST to extract all defined classes, functions, and method signatures with line numbers.",
    parameters={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Path to Python or JS/TS file to parse."}
        },
        "required": ["path"]
    },
    is_dangerous=False
)
def list_classes_and_functions(path: str) -> ToolResult:
    try:
        file_path = Path(path).resolve()
        if not file_path.exists():
            return ToolResult(success=False, output="", error=f"File not found: {path}")

        code = file_path.read_text(encoding="utf-8", errors="replace")
        lines_output = [f"🧩 Symbols in {file_path.name}:"]

        if file_path.suffix == ".py":
            tree = ast.parse(code)
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    lines_output.append(f"  • [Class] line {node.lineno}: {node.name}")
                elif isinstance(node, ast.FunctionDef):
                    args = [a.arg for a in node.args.args]
                    lines_output.append(f"  • [Func]  line {node.lineno}: {node.name}({', '.join(args)})")
                elif isinstance(node, ast.AsyncFunctionDef):
                    args = [a.arg for a in node.args.args]
                    lines_output.append(f"  • [Async] line {node.lineno}: async {node.name}({', '.join(args)})")
        else:
            # Basic regex fallback for JS/TS/Other languages
            pattern = re.compile(r'(function\s+\w+|class\s+\w+|\w+\s*=\s*\(.*?\)\s*=>)', re.MULTILINE)
            for i, line in enumerate(code.splitlines(), start=1):
                if pattern.search(line):
                    lines_output.append(f"  • [Symbol] line {i}: {line.strip()}")

        return ToolResult(success=True, output="\n".join(lines_output))
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))

@registry.register(
    name="find_symbol_definition",
    description="Search codebase directory to locate where a function, class, or variable symbol is defined.",
    parameters={
        "type": "object",
        "properties": {
            "symbol_name": {"type": "string", "description": "Symbol/function name to search for."},
            "root_dir": {"type": "string", "description": "Root directory to search (default '.')."}
        },
        "required": ["symbol_name"]
    },
    is_dangerous=False
)
def find_symbol_definition(symbol_name: str, root_dir: str = ".") -> ToolResult:
    try:
        target_dir = Path(root_dir).resolve()
        matches = []

        py_pattern = re.compile(rf'(def\s+{re.escape(symbol_name)}|class\s+{re.escape(symbol_name)})')
        
        for file_path in target_dir.glob("**/*.py"):
            if "venv" in str(file_path) or ".git" in str(file_path):
                continue
            try:
                content = file_path.read_text(encoding="utf-8", errors="ignore")
                for i, line in enumerate(content.splitlines(), start=1):
                    if py_pattern.search(line):
                        matches.append(f"  • {file_path.relative_to(target_dir)}: line {i}: {line.strip()}")
            except Exception:
                pass

        if not matches:
            return ToolResult(success=True, output=f"No AST definitions found for symbol '{symbol_name}'.")

        output = [f"🔍 Found {len(matches)} definition(s) for '{symbol_name}':"] + matches
        return ToolResult(success=True, output="\n".join(output))
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="analyze_file_structure",
    description="Analyze the structure of a Python file, showing imports, classes, functions, variables, and overall complexity.",
    parameters={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Path to Python source file to analyze."}
        },
        "required": ["path"]
    },
    is_dangerous=False
)
def analyze_file_structure(path: str) -> ToolResult:
    try:
        file_path = Path(path).resolve()
        if not file_path.exists():
            return ToolResult(success=False, output="", error=f"File not found: {path}")

        code = file_path.read_text(encoding="utf-8", errors="replace")
        lines_output = [f"📊 File Structure: {file_path.name}"]
        lines_output.append(f"📁 Path: {file_path}")
        lines_output.append(f"📏 Lines: {len(code.splitlines())}")

        if file_path.suffix == ".py":
            tree = ast.parse(code)
            imports = []
            classes = []
            functions = []
            variables = []

            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        imports.append(alias.name)
                elif isinstance(node, ast.ImportFrom):
                    module = node.module or ""
                    names = [a.name for a in node.names]
                    imports.append(f"from {module} import {', '.join(names)}")
                elif isinstance(node, ast.ClassDef):
                    classes.append({"name": node.name, "line": node.lineno, "bases": [b.id for b in node.bases if isinstance(b, ast.Name)]})
                elif isinstance(node, ast.FunctionDef) or isinstance(node, ast.AsyncFunctionDef):
                    functions.append({"name": node.name, "line": node.lineno, "args": [a.arg for a in node.args.args]})
                elif isinstance(node, ast.Assign):
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            variables.append({"name": target.id, "line": node.lineno})

            lines_output.append(f"📥 Imports: {len(imports)}")
            for imp in imports[:10]:
                lines_output.append(f"  • {imp}")
            if len(imports) > 10:
                lines_output.append(f"  ... (+{len(imports) - 10} more)")

            lines_output.append(f"🏛 Classes: {len(classes)}")
            for c in classes:
                lines_output.append(f"  • [line {c['line']}] class {c['name']}{('(' + ', '.join(c['bases']) + ')') if c['bases'] else ''}")

            lines_output.append(f"⚡ Functions: {len(functions)}")
            for f in functions:
                args_str = ", ".join(f['args'])
                lines_output.append(f"  • [line {f['line']}] {f['name']}({args_str})")

            lines_output.append(f"📊 Variables: {len(variables)}")
            for v in variables[:10]:
                lines_output.append(f"  • [line {v['line']}] {v['name']}")
            if len(variables) > 10:
                lines_output.append(f"  ... (+{len(variables) - 10} more)")
        else:
            lines_output.append("⚠️ Non-Python file: basic regex analysis only.")
            lines_output.append(f"📄 Content preview (first 5 lines):")
            for i, line in enumerate(code.splitlines()[:5], 1):
                lines_output.append(f"  {i}: {line}")

        return ToolResult(success=True, output="\n".join(lines_output))
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
