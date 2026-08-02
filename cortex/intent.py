import re
from typing import Dict, Any

class IntentRouter:
    """
    Natural Language Intent Router for parsing English & Hinglish user prompts into actionable agent workflows.
    """
    def parse_intent(self, text: str) -> Dict[str, Any]:
        lower_text = text.lower().strip()

        # Check for 100-Agent Swarm Intent
        if any(w in lower_text for w in ["100 agents", "swarm", "massive project", "parallel workers", "bada project"]):
            return {"intent": "SWARM_100", "payload": text}

        # Check for Fix Intent
        if any(w in lower_text for w in ["fix", "bug", "error", "sahi karo", "repair", "patch", "crash"]):
            return {"intent": "FIX", "payload": text}

        # Check for Build / Architect Intent
        if any(w in lower_text for w in ["build", "banao", "create app", "make app", "nayi app", "generate app", "fullstack"]):
            return {"intent": "BUILD", "payload": text}

        # Check for Audit Intent
        if any(w in lower_text for w in ["audit", "security", "check bugs", "vulnerability", "inspect code", "check karo"]):
            return {"intent": "AUDIT", "payload": text}

        # Check for Plan Intent
        if any(w in lower_text for w in ["plan", "blueprint", "architecture", "design doc"]):
            return {"intent": "PLAN", "payload": text}

        return {"intent": "CHAT", "payload": text}

intent_router = IntentRouter()
