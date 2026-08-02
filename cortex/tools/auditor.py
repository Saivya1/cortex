import os
import ast
import re
from pathlib import Path
from cortex.tools.base import registry, ToolResult

@registry.register(
    name="audit_code",
    description="Perform deep security, bug, and quality audit on code files or directories.",
    parameters={
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to file or directory to audit."
            }
        },
        "required": ["path"]
    },
    is_dangerous=False
)
def audit_code(path: str) -> ToolResult:
    try:
        target = Path(path).resolve()
        if not target.exists():
            return ToolResult(success=False, output="", error=f"Path not found: {path}")

        files_to_audit = []
        if target.is_file():
            files_to_audit.append(target)
        else:
            for p in target.rglob("*"):
                if p.is_file() and p.suffix in [".py", ".js", ".ts", ".jsx", ".tsx", ".go", ".rs", ".json"]:
                    if not any(x in str(p) for x in ["node_modules", ".git", "__pycache__", "venv", ".venv"]):
                        files_to_audit.append(p)

        audit_results = []
        for file in files_to_audit[:30]:
            rel_file = file.relative_to(target if target.is_dir() else target.parent)
            findings = []

            try:
                content = file.read_text(encoding="utf-8", errors="replace")
                
                # Check for hardcoded secrets
                if re.search(r'(?i)(api[_-]?key|secret|password|auth_token)\s*=\s*[\'"][A-Za-z0-9_\-]{8,}[\'"]', content):
                    findings.append("⚠️ [SECURITY] Potential hardcoded API key or secret token detected.")

                # Check for unsafe eval/exec
                if "eval(" in content or "exec(" in content:
                    findings.append("🔴 [CRITICAL] Unsafe eval() or exec() usage detected.")

                # Check Python AST syntax if Python file
                if file.suffix == ".py":
                    try:
                        ast.parse(content)
                    except SyntaxError as syn_err:
                        findings.append(f"❌ [SYNTAX ERROR] Line {syn_err.lineno}: {syn_err.msg}")

                # Check unhandled exception pass
                if "except:" in content or "except Exception:" in content:
                    if "pass" in content:
                        findings.append("💡 [QUALITY] Silent exception catching ('except: pass') found.")

            except Exception as e:
                findings.append(f"Could not read file: {str(e)}")

            if findings:
                audit_results.append(f"📄 File: {rel_file}\n" + "\n".join(f"  • {f}" for f in findings))
            else:
                audit_results.append(f"📄 File: {rel_file} → [bold green]PASSED[/bold green] (No major issues detected)")

        output = f"Audit Report for {target} ({len(files_to_audit)} files scanned):\n\n" + "\n\n".join(audit_results)
        return ToolResult(success=True, output=output)
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
