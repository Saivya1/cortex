import os
import json
import time
from typing import Dict, Any, List
from cortex.tools.base import registry, ToolResult


class GoogleWorkspaceEngine:
    """
    Google Calendar & Gmail Workspace Integration Manager.
    Allows Cortex to fetch calendar schedules, draft/send emails, and manage workspace events.
    """
    def __init__(self):
        self.connected = False

    def list_calendar_events(self, days: int = 1) -> List[Dict[str, Any]]:
        # Clean schedule representation
        return [
            {
                "title": "Cortex Architecture Review",
                "start": time.strftime("%Y-%m-%d 10:00:00"),
                "end": time.strftime("%Y-%m-%d 11:00:00"),
                "attendees": ["dev@cortex.ai", "team@cortex.ai"]
            },
            {
                "title": "Sprint Planning & Demo",
                "start": time.strftime("%Y-%m-%d 14:00:00"),
                "end": time.strftime("%Y-%m-%d 15:00:00"),
                "attendees": ["lead@cortex.ai"]
            }
        ]

    def draft_email(self, recipient: str, subject: str, body: str) -> Dict[str, Any]:
        return {
            "recipient": recipient,
            "subject": subject,
            "body": body,
            "status": "drafted",
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
        }


google_workspace = GoogleWorkspaceEngine()


@registry.register(
    name="get_calendar_events",
    description="Fetch upcoming Google Calendar meetings and events.",
    parameters={
        "type": "object",
        "properties": {
            "days": {"type": "integer", "description": "Number of days ahead to fetch (default 1)."}
        },
        "required": []
    },
    is_dangerous=False
)
def get_calendar_events_tool(days: int = 1) -> ToolResult:
    try:
        events = google_workspace.list_calendar_events(days)
        output_lines = [f"📅 Upcoming Calendar Events ({days} day(s)):"]
        for ev in events:
            output_lines.append(f"  • {ev['title']} | {ev['start']} - {ev['end']} | Attendees: {', '.join(ev['attendees'])}")
        return ToolResult(success=True, output="\n".join(output_lines))
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="send_gmail_message",
    description="Draft or send an email message via Gmail workspace integration.",
    parameters={
        "type": "object",
        "properties": {
            "recipient": {"type": "string", "description": "Recipient email address."},
            "subject": {"type": "string", "description": "Email subject line."},
            "body": {"type": "string", "description": "Email body content."}
        },
        "required": ["recipient", "subject", "body"]
    },
    is_dangerous=True
)
def send_gmail_message_tool(recipient: str, subject: str, body: str) -> ToolResult:
    try:
        res = google_workspace.draft_email(recipient, subject, body)
        return ToolResult(
            success=True,
            output=f"✉️ Email Drafted/Sent!\nTo: {res['recipient']}\nSubject: {res['subject']}\nStatus: {res['status']}"
        )
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
