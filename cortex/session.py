import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional
from cortex.config import CONFIG_DIR

SESSIONS_DIR = CONFIG_DIR / "sessions"

class SessionManager:
    def __init__(self):
        SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
        self.current_session: Optional[str] = None

    def create_session(self, name: str = None) -> str:
        session_id = str(uuid.uuid4())[:8]
        session_file = SESSIONS_DIR / f"{session_id}.json"

        session_data = {
            "id": session_id,
            "name": name or f"Session {session_id}",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "messages": [],
            "metadata": {
                "model": "",
                "provider": "",
                "message_count": 0,
                "total_tokens": 0
            }
        }

        with open(session_file, "w") as f:
            json.dump(session_data, f, indent=2)

        self.current_session = session_id
        return session_id

    def load_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        session_file = SESSIONS_DIR / f"{session_id}.json"
        if not session_file.exists():
            return None

        with open(session_file) as f:
            return json.load(f)

    def save_session(self, session_id: str, session_data: Dict[str, Any]):
        session_file = SESSIONS_DIR / f"{session_id}.json"
        session_data["updated_at"] = datetime.now().isoformat()
        with open(session_file, "w") as f:
            json.dump(session_data, f, indent=2)

    def add_message(self, session_id: str, role: str, content: str, **kwargs):
        session_data = self.load_session(session_id)
        if not session_data:
            return

        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
            **kwargs
        }

        session_data["messages"].append(message)
        session_data["metadata"]["message_count"] = len(session_data["messages"])
        self.save_session(session_id, session_data)

    def fork_session(self, session_id: str, from_message_index: int = None) -> str:
        session_data = self.load_session(session_id)
        if not session_data:
            return None

        new_id = str(uuid.uuid4())[:8]
        new_session = {
            "id": new_id,
            "name": f"Fork of {session_data['name']}",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "messages": session_data["messages"][:from_message_index] if from_message_index else session_data["messages"].copy(),
            "metadata": session_data["metadata"].copy()
        }
        new_session["metadata"]["forked_from"] = session_id

        session_file = SESSIONS_DIR / f"{new_id}.json"
        with open(session_file, "w") as f:
            json.dump(new_session, f, indent=2)

        self.current_session = new_id
        return new_id

    def list_sessions(self) -> List[Dict[str, Any]]:
        sessions = []
        for f in SESSIONS_DIR.glob("*.json"):
            with open(f) as file:
                data = json.load(file)
                sessions.append({
                    "id": data["id"],
                    "name": data["name"],
                    "created_at": data["created_at"],
                    "updated_at": data["updated_at"],
                    "message_count": data["metadata"]["message_count"],
                    "total_tokens": data["metadata"].get("total_tokens", 0)
                })
        return sorted(sessions, key=lambda x: x["updated_at"], reverse=True)

    def delete_session(self, session_id: str) -> bool:
        session_file = SESSIONS_DIR / f"{session_id}.json"
        if session_file.exists():
            session_file.unlink()
            if self.current_session == session_id:
                self.current_session = None
            return True
        return False

    def resume_session(self, session_id: str) -> bool:
        if self.load_session(session_id):
            self.current_session = session_id
            return True
        return False

    def get_current_session(self) -> Optional[str]:
        return self.current_session

    def export_session(self, session_id: str, format: str = "json") -> str:
        session_data = self.load_session(session_id)
        if not session_data:
            return ""

        if format == "json":
            return json.dumps(session_data, indent=2)
        elif format == "markdown":
            lines = [f"# {session_data['name']}", f"\nCreated: {session_data['created_at']}\n"]
            for msg in session_data["messages"]:
                role = msg["role"].upper()
                lines.append(f"\n## {role}\n\n{msg['content']}\n")
            return "\n".join(lines)
        elif format == "txt":
            lines = [f"Session: {session_data['name']}"]
            for msg in session_data["messages"]:
                lines.append(f"[{msg['role'].upper()}] {msg['content']}")
            return "\n".join(lines)
        return ""


session_manager = SessionManager()
