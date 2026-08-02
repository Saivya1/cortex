import time
import threading
from typing import Dict, Any, List
from cortex.tools.base import registry, ToolResult

class TaskScheduler:
    def __init__(self):
        self.jobs: Dict[str, Dict[str, Any]] = {}
        self._counter = 0

    def add_timer(self, delay_seconds: int, task_description: str) -> str:
        self._counter += 1
        job_id = f"job-{self._counter:03d}"
        
        def runner():
            time.sleep(delay_seconds)
            # Log job completion
            self.jobs[job_id]["status"] = "COMPLETED"

        thread = threading.Thread(target=runner, daemon=True)
        self.jobs[job_id] = {
            "id": job_id,
            "type": "timer",
            "delay": delay_seconds,
            "task": task_description,
            "status": "RUNNING",
            "thread": thread
        }
        thread.start()
        return job_id

    def list_jobs(self) -> List[Dict[str, Any]]:
        clean_jobs = []
        for j_id, j in self.jobs.items():
            clean_jobs.append({
                "id": j["id"],
                "type": j["type"],
                "task": j["task"],
                "status": j["status"]
            })
        return clean_jobs

scheduler = TaskScheduler()

@registry.register(
    name="schedule_timer",
    description="Set a background timer to run a reminder or task after specified seconds.",
    parameters={
        "type": "object",
        "properties": {
            "delay_seconds": {"type": "integer", "description": "Delay in seconds before task fires."},
            "task_description": {"type": "string", "description": "Description of reminder or task."}
        },
        "required": ["delay_seconds", "task_description"]
    },
    is_dangerous=False
)
def schedule_timer(delay_seconds: int, task_description: str) -> ToolResult:
    try:
        job_id = scheduler.add_timer(delay_seconds, task_description)
        return ToolResult(success=True, output=f"Successfully scheduled background job '{job_id}' to run in {delay_seconds} seconds.")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))

@registry.register(
    name="list_schedules",
    description="List all active background timers and scheduled jobs.",
    parameters={"type": "object", "properties": {}, "required": []},
    is_dangerous=False
)
def list_schedules() -> ToolResult:
    try:
        jobs = scheduler.list_jobs()
        if not jobs:
            return ToolResult(success=True, output="No active background scheduled jobs.")
        output = "\n".join(f"• [{j['id']}] {j['type'].upper()} ({j['status']}): {j['task']}" for j in jobs)
        return ToolResult(success=True, output=output)
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
