import requests
from cortex.tools.base import registry, ToolResult

@registry.register(
    name="send_discord_notification",
    description="Sends a Discord notification via Webhook URL",
    parameters={
        "type":"object",
        "properties": {
            "webhook_url": {
                "type": "string", 
                "description": "Discord incoming webhook URL."
            },
            "message": {
                "type": "string", 
                "description": "Text message content to send."}
        },
        "required": ["webhook_url", "message"]
    },
    is_dangerous=False
)
def send_discord_notification(webhook_url: str, message: str) -> ToolResult:
    try:
        response = requests.post(webhook_url, json={"content": message}, timeout=10)
        if response.status_code in (200,204):
            return ToolResult(success=True, output="Discord notification sent successfully.")
        return ToolResult(success=False, output="", error=f"HTTP Error {response.status_code}: {response.text}")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))