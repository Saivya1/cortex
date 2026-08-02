import inspect
from typing import Callable, Any, Dict, List, Optional
from pydantic import BaseModel

class ToolResult(BaseModel):
    success: bool
    output: str
    error: Optional[str] = None

class Tool:
    def __init__(
        self,
        name: str,
        description: str,
        func: Callable[..., ToolResult],
        parameters: Dict[str, Any],
        is_dangerous: bool = False
    ):
        self.name = name
        self.description = description
        self.func = func
        self.parameters = parameters
        self.is_dangerous = is_dangerous

    def execute(self, **kwargs) -> ToolResult:
        try:
            return self.func(**kwargs)
        except Exception as e:
            return ToolResult(success=False, output="", error=str(e))

class ToolRegistry:
    def __init__(self):
        self._tools: Dict[str, Tool] = {}

    def register(
        self,
        name: str,
        description: str,
        parameters: Dict[str, Any],
        is_dangerous: bool = False
    ):
        def decorator(func: Callable[..., ToolResult]):
            tool = Tool(
                name=name,
                description=description,
                func=func,
                parameters=parameters,
                is_dangerous=is_dangerous
            )
            self._tools[name] = tool
            return func
        return decorator

    def get_tool(self, name: str) -> Optional[Tool]:
        return self._tools.get(name)

    def list_tools(self) -> List[Tool]:
        return list(self._tools.values())

    def get_schemas(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": t.name,
                "description": t.description,
                "parameters": t.parameters,
                "is_dangerous": t.is_dangerous
            }
            for t in self._tools.values()
        ]

registry = ToolRegistry()
