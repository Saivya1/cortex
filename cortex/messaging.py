import time
from typing import Dict, Any, List
from cortex.tools.base import registry, ToolResult

class InterAgentMessageBus:
    def __init__(self):
        self.messages: List[Dict[str, Any]] = []

    def send(self, sender: str, recipient: str, message: str) -> Dict[str, Any]:
        msg_obj = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "sender": sender,
            "recipient": recipient,
            "message": message
        }
        self.messages.append(msg_obj)
        return msg_obj

    def get_messages(self, recipient: str = None) -> List[Dict[str, Any]]:
        if not recipient:
            return self.messages
        return [m for m in self.messages if m["recipient"] == recipient or m["recipient"] == "all"]

message_bus = InterAgentMessageBus()

@registry.register(
    name="send_agent_message",
    description="Send an inter-agent message or update to another sub-agent worker in the swarm.",
    parameters={
        "type": "object",
        "properties": {
            "sender": {"type": "string", "description": "Sender worker ID."},
            "recipient": {"type": "string", "description": "Recipient worker ID or 'all'."},
            "message": {"type": "string", "description": "Message or status update content."}
        },
        "required": ["sender", "recipient", "message"]
    },
    is_dangerous=False
)
def send_agent_message(sender: str, recipient: str, message: str) -> ToolResult:
    try:
        msg = message_bus.send(sender, recipient, message)
        return ToolResult(success=True, output=f"Message sent from {sender} to {recipient}: '{message}'")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
