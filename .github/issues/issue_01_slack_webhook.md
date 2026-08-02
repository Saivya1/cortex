# Good First Issue: Add Slack Webhook Integration Tool

**Label:** `good first issue`, `help wanted`, `enhancement`  
**Difficulty:** Beginner  

### 🚀 Goal
Implement a new tool `send_slack_notification` in `cortex/tools/slack.py` that allows Cortex to send Slack channel notifications via incoming webhooks.

### 📝 Requirements
- Create file `cortex/tools/slack.py`
- Register tool `send_slack_notification` using `@registry.register`
- Inputs: `webhook_url` (string), `message` (string)
- Returns: `ToolResult(success=True, output=...)`
- Import module in `cortex/tools/__init__.py`

### 📁 Target File
- `cortex/tools/slack.py`
