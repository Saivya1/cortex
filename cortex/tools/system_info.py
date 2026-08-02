import os
import platform
import psutil
from cortex.tools.base import registry, ToolResult

@registry.register(
    name="get_system_info",
    description="Get system specifications including OS, CPU count, RAM usage, and disk usage.",
    parameters={
        "type": "object",
        "properties": {},
        "required": []
    },
    is_dangerous=False
)
def get_system_info() -> ToolResult:
    try:
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        info = [
            f"OS: {platform.system()} {platform.release()} ({platform.architecture()[0]})",
            f"Machine: {platform.machine()} / Processor: {platform.processor() or 'N/A'}",
            f"CPU Cores: {psutil.cpu_count(logical=False)} physical, {psutil.cpu_count(logical=True)} logical",
            f"CPU Usage: {psutil.cpu_percent(interval=0.5)}%",
            f"RAM: {mem.used / (1024**3):.2f} GB used / {mem.total / (1024**3):.2f} GB total ({mem.percent}%)",
            f"Disk: {disk.used / (1024**3):.2f} GB used / {disk.total / (1024**3):.2f} GB total ({disk.percent}%)",
            f"Current User: {os.getlogin() if hasattr(os, 'getlogin') else 'N/A'}",
            f"Current Working Dir: {os.getcwd()}"
        ]
        return ToolResult(success=True, output="\n".join(info))
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))

@registry.register(
    name="list_processes",
    description="List active processes on the system sorted by CPU or Memory usage.",
    parameters={
        "type": "object",
        "properties": {
            "sort_by": {
                "type": "string",
                "description": "Sort by 'memory' or 'cpu'. Default is 'memory'."
            },
            "limit": {
                "type": "integer",
                "description": "Number of processes to list (default 15)."
            }
        },
        "required": []
    },
    is_dangerous=False
)
def list_processes(sort_by: str = "memory", limit: int = 15) -> ToolResult:
    try:
        processes = []
        for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']):
            try:
                processes.append(proc.info)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

        if sort_by == "cpu":
            processes.sort(key=lambda p: p['cpu_percent'] or 0, reverse=True)
        else:
            processes.sort(key=lambda p: p['memory_percent'] or 0, reverse=True)

        lines = [f"{'PID':<8} {'CPU %':<8} {'MEM %':<8} {'NAME'}"]
        lines.append("-" * 45)
        for p in processes[:limit]:
            lines.append(f"{p['pid']:<8} {p['cpu_percent'] or 0:<8.1f} {p['memory_percent'] or 0:<8.1f} {p['name']}")

        return ToolResult(success=True, output="\n".join(lines))
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
