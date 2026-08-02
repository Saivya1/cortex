# Contributing to Cortex

Thank you for your interest in contributing to **Cortex**! We welcome contributions from developers of all skill levels—whether you are building a new tool, fixing a bug, or expanding documentation.

---

## 🛠️ How to Write a Custom Tool (Under 10 Lines of Code)

Adding a new tool to Cortex takes less than 2 minutes using Python decorators.

### Example: Adding a Slack Webhook Tool

Create a new Python file in `cortex/tools/slack.py`:

```python
import requests
from cortex.tools.base import registry, ToolResult

@registry.register(
    name="send_slack_notification",
    description="Send a message notification to a Slack channel via Webhook URL.",
    parameters={
        "type": "object",
        "properties": {
            "webhook_url": {"type": "string", "description": "Slack incoming webhook URL."},
            "message": {"type": "string", "description": "Text message content to send."}
        },
        "required": ["webhook_url", "message"]
    },
    is_dangerous=False
)
def send_slack_notification(webhook_url: str, message: str) -> ToolResult:
    try:
        response = requests.post(webhook_url, json={"text": message}, timeout=10)
        if response.status_code == 200:
            return ToolResult(success=True, output="Slack notification sent successfully.")
        return ToolResult(success=False, output="", error=f"HTTP Error {response.status_code}: {response.text}")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
```

Then import your tool module in `cortex/tools/__init__.py`:

```python
import cortex.tools.slack
```

That's it! Your tool will automatically register and be accessible via `cortex tools` and the AI agent loop.

---

## 🚀 Development Workflow

1. **Fork & Clone Repository:**
   ```bash
   git clone https://github.com/your-username/cortex.git
   cd cortex
   ```

2. **Install Editable Package:**
   ```bash
   pip install -e .
   ```

3. **Create Feature Branch:**
   ```bash
   git checkout -b feat/my-new-tool
   ```

4. **Verify Tool Registration:**
   ```bash
   cortex tools
   ```

5. **Commit and Push:**
   ```bash
   git commit -m "feat(tools): add send_slack_notification tool"
   git push origin feat/my-new-tool
   ```

6. **Open Pull Request:**
   Submit a PR on GitHub with a description of your tool or feature.

---

## 📋 Coding Guidelines

- Write clean, type-annotated Python code (`typing.Dict`, `typing.List`, `typing.Optional`).
- Use standard exception handling and return `ToolResult(success=False, output="", error=str(e))` on failures.
- Mark destructive or mutating tools (file modifications, system alterations) as `is_dangerous=True`.

---

## 💡 Looking for Ideas?

Check out GitHub issues tagged [`good first issue`](https://github.com/your-username/cortex/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22) for easy tasks to get started!
