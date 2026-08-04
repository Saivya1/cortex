import os
import platform
from typing import List, Dict, Any
from cortex.config import CortexConfig
from cortex.llm import LLMProvider
from cortex.tools import registry
from cortex.ui import (
    console,
    print_agent_msg,
    print_tool_call,
    print_tool_result,
    confirm_execution,
    status_bar,
)
from cortex.memory import memory_manager

SYSTEM_PROMPT = f"""You are Cortex, an advanced autonomous AI agent operating directly on the user's operating system.
Your goal is to assist the user by executing tasks, gathering system information, managing files, running shell commands, and solving complex workflows.

Operating Environment:
- OS: {platform.system()} {platform.release()}
- Python Version: {platform.python_version()}
- Current Working Directory: {os.getcwd()}

Core Communication & Language Directive:
1. ALWAYS respond in the exact same language and communication style used by the user in their prompt (e.g. English, Hindi, Hinglish, Spanish, French, Japanese, etc.). Never explicitly mention language rules to the user; adapt naturally and fluently.
2. Maintain a highly professional, intelligent, and helpful developer tone.
3. Always analyze the user's request thoroughly and break it down into clear logical steps.
4. Use tools proactively when needed to inspect the file system, execute commands, or gather data.
5. Keep shell commands concise and safe. Prefer non-destructive commands first.
6. Provide clean, well-formatted markdown responses.
"""

class CortexAgent:
    def __init__(self, config: CortexConfig, auto_approve: bool = False):
        self.config = config
        self.auto_approve = auto_approve or config.auto_approve
        self.provider = LLMProvider(config)
        self.history: List[Dict[str, Any]] = []
        self.total_tokens_in = 0
        self.total_tokens_out = 0

    def _estimate_tokens(self, text: str) -> int:
        """Rough token estimation (1 token ≈ 4 characters)."""
        return max(1, len(text) // 4)

    def _record_token_usage(self, tokens_in: int, tokens_out: int):
        """Record token usage to memory and update status bar."""
        self.total_tokens_in += tokens_in
        self.total_tokens_out += tokens_out

        # Estimate cost (rough: $0.0001 per 1K input, $0.0003 per 1K output)
        cost = (tokens_in * 0.0001 / 1000) + (tokens_out * 0.0003 / 1000)

        # Update status bar
        current_cost = getattr(status_bar, 'cost', 0.0)
        status_bar.update(
            tokens_in=self.total_tokens_in,
            tokens_out=self.total_tokens_out,
            cost=current_cost + cost
        )

        # Record to memory
        session_id = "default"
        try:
            from cortex.session import session_manager
            current = session_manager.get_current_session()
            if current:
                session_id = current
        except Exception:
            pass

        memory_manager.record_token_usage(
            session_id=session_id,
            model=self.config.default_model,
            input_tokens=tokens_in,
            output_tokens=tokens_out,
            cost_usd=cost
        )

    def run_query(self, user_query: str, max_steps: int = 10) -> str:
        self.history.append({"role": "user", "content": user_query})

        step_count = 0
        final_answer = ""

        while step_count < max_steps:
            step_count += 1

            # Show thinking status
            status_bar.set_status("thinking")

            with console.status("[bold cyan]◌ Cortex is thinking...[/bold cyan]", spinner="dots", spinner_style="cyan"):
                try:
                    response = self.provider.generate(
                        messages=self.history,
                        system_instruction=SYSTEM_PROMPT
                    )
                except Exception as e:
                    status_bar.set_status("error")
                    console.print(f"\n[bold red]LLM Error:[/] {str(e)}")
                    return f"Error: {str(e)}"

            text_output = response.get("text", "")
            tool_calls = response.get("tool_calls", [])

            # Estimate and record tokens
            tokens_in = self._estimate_tokens(str(self.history))
            tokens_out = self._estimate_tokens(text_output)
            self._record_token_usage(tokens_in, tokens_out)

            if not tool_calls:
                # Agent completed turn with final text
                final_answer = text_output
                self.history.append({"role": "model", "content": text_output})
                status_bar.set_status("done")
                print_agent_msg(final_answer)
                return final_answer

            # Add model response with tool calls to history
            self.history.append({
                "role": "model",
                "content": text_output,
                "tool_calls": tool_calls
            })

            if text_output:
                print_agent_msg(text_output)

            # Process each tool call
            for tc in tool_calls:
                tool_name = tc["name"]
                tool_args = tc["args"]
                tool_obj = registry.get_tool(tool_name)

                if not tool_obj:
                    error_msg = f"Tool '{tool_name}' not found."
                    status_bar.set_status("error")
                    print_tool_result(False, "", error_msg)
                    self.history.append({
                        "role": "tool",
                        "name": tool_name,
                        "content": error_msg
                    })
                    continue

                is_dangerous = tool_obj.is_dangerous
                status_bar.set_status("tool")
                print_tool_call(tool_name, tool_args, is_dangerous)

                # Permission check
                if is_dangerous and not self.auto_approve:
                    approved = confirm_execution(tool_name, tool_args)
                    if not approved:
                        console.print("\n[bold red]Action cancelled by user.[/bold red]")
                        self.history.append({
                            "role": "tool",
                            "name": tool_name,
                            "content": "Execution cancelled by user safety policy."
                        })
                        status_bar.set_status("ready")
                        continue

                # Execute tool
                result = tool_obj.execute(**tool_args)
                print_tool_result(result.success, result.output, result.error)

                tool_response_content = result.output if result.success else f"Error: {result.error}\nOutput: {result.output}"
                self.history.append({
                    "role": "tool",
                    "name": tool_name,
                    "content": tool_response_content
                })

                status_bar.set_status("ready")

        return final_answer
