import os
import json
import time
from pathlib import Path
from typing import Dict, List, Optional, Any
from cortex.tools.base import registry, ToolResult
from cortex.config import CONFIG_DIR

SKILLS_DIR = CONFIG_DIR / "skills"
SKILLS_INDEX_FILE = CONFIG_DIR / "skills_index.json"

class SkillManager:
    def __init__(self):
        self.skills: Dict[str, Dict[str, Any]] = {}
        self._load_index()
        self._load_skills()

    def _load_index(self):
        if SKILLS_INDEX_FILE.exists():
            try:
                with open(SKILLS_INDEX_FILE, "r", encoding="utf-8") as f:
                    self.skills = json.load(f)
            except Exception:
                self.skills = {}

    def _save_index(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with open(SKILLS_INDEX_FILE, "w", encoding="utf-8") as f:
            json.dump(self.skills, f, indent=2)

    def _load_skills(self):
        SKILLS_DIR.mkdir(parents=True, exist_ok=True)
        for skill_file in SKILLS_DIR.glob("*.md"):
            name = skill_file.stem
            if name not in self.skills:
                self.skills[name] = {
                    "name": name,
                    "file": str(skill_file),
                    "created": skill_file.stat().st_ctime,
                    "updated": skill_file.stat().st_mtime,
                    "active": True
                }
        self._save_index()

    def create_skill(self, name: str, description: str, instructions: str) -> Path:
        SKILLS_DIR.mkdir(parents=True, exist_ok=True)
        skill_path = SKILLS_DIR / f"{name}.md"
        
        content = f"""# {name}

**Description:** {description}

**Created:** {time.strftime("%Y-%m-%d %H:%M:%S")}

---

## Instructions

{instructions}
"""
        skill_path.write_text(content, encoding="utf-8")
        
        self.skills[name] = {
            "name": name,
            "file": str(skill_path),
            "description": description,
            "created": time.time(),
            "updated": time.time(),
            "active": True
        }
        self._save_index()
        return skill_path

    def get_skill(self, name: str) -> Optional[Dict[str, Any]]:
        return self.skills.get(name)

    def list_skills(self, active_only: bool = False) -> List[Dict[str, Any]]:
        skills = list(self.skills.values())
        if active_only:
            skills = [s for s in skills if s.get("active", True)]
        return sorted(skills, key=lambda x: x.get("updated", 0), reverse=True)

    def load_skill_content(self, name: str) -> Optional[str]:
        skill = self.skills.get(name)
        if not skill or not skill.get("active", True):
            return None
        try:
            return Path(skill["file"]).read_text(encoding="utf-8")
        except Exception:
            return None

    def get_active_skills_context(self) -> str:
        active = [s for s in self.skills.values() if s.get("active", True)]
        if not active:
            return ""
        contexts = []
        for skill in active:
            content = self.load_skill_content(skill["name"])
            if content:
                contexts.append(f"### Skill: {skill['name']}\n{content}")
        return "\n\n".join(contexts)

    def toggle_skill(self, name: str, active: bool) -> bool:
        if name in self.skills:
            self.skills[name]["active"] = active
            self.skills[name]["updated"] = time.time()
            self._save_index()
            return True
        return False

    def delete_skill(self, name: str) -> bool:
        if name in self.skills:
            skill_file = Path(self.skills[name]["file"])
            if skill_file.exists():
                skill_file.unlink()
            del self.skills[name]
            self._save_index()
            return True
        return False


skill_manager = SkillManager()


@registry.register(
    name="create_skill",
    description="Save a new reusable Markdown skill to Cortex's persistent skill library so it gets smarter over time.",
    parameters={
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Unique skill name (alphanumeric, underscores)."},
            "description": {"type": "string", "description": "Brief description of what this skill does."},
            "instructions": {"type": "string", "description": "Full Markdown instructions for the skill."}
        },
        "required": ["name", "description", "instructions"]
    },
    is_dangerous=False
)
def create_skill(name: str, description: str, instructions: str) -> ToolResult:
    try:
        if not name.replace("_", "").replace("-", "").isalnum():
            return ToolResult(success=False, output="", error="Skill name must be alphanumeric with underscores/hyphens only")
        path = skill_manager.create_skill(name, description, instructions)
        return ToolResult(success=True, output=f"Successfully synthesized and saved skill '{name}' to {path}")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="list_skills",
    description="List all persistent skills stored in Cortex's self-improving skill library.",
    parameters={
        "type": "object",
        "properties": {
            "active_only": {"type": "boolean", "description": "Show only active skills (default true)."}
        },
        "required": []
    },
    is_dangerous=False
)
def list_skills(active_only: bool = True) -> ToolResult:
    try:
        skills = skill_manager.list_skills(active_only=active_only)
        if not skills:
            return ToolResult(success=True, output="No skills found in library.")
        output = "\n".join(
            f"• **{s['name']}** {'✅' if s.get('active', True) else '❌'} — {s.get('description', 'No description')}"
            for s in skills
        )
        return ToolResult(success=True, output=output)
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="load_skill",
    description="Load and display a specific skill's full Markdown content.",
    parameters={
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Skill name to load."}
        },
        "required": ["name"]
    },
    is_dangerous=False
)
def load_skill(name: str) -> ToolResult:
    try:
        content = skill_manager.load_skill_content(name)
        if not content:
            return ToolResult(success=False, output="", error=f"Skill '{name}' not found or inactive.")
        return ToolResult(success=True, output=content)
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="toggle_skill",
    description="Activate or deactivate a skill in the library.",
    parameters={
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Skill name."},
            "active": {"type": "boolean", "description": "True to activate, false to deactivate."}
        },
        "required": ["name", "active"]
    },
    is_dangerous=False
)
def toggle_skill(name: str, active: bool) -> ToolResult:
    try:
        if skill_manager.toggle_skill(name, active):
            return ToolResult(success=True, output=f"Skill '{name}' {'activated' if active else 'deactivated'}.")
        return ToolResult(success=False, output="", error=f"Skill '{name}' not found.")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="delete_skill",
    description="Permanently delete a skill from the library.",
    parameters={
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Skill name to delete."}
        },
        "required": ["name"]
    },
    is_dangerous=True
)
def delete_skill(name: str) -> ToolResult:
    try:
        if skill_manager.delete_skill(name):
            return ToolResult(success=True, output=f"Skill '{name}' permanently deleted.")
        return ToolResult(success=False, output="", error=f"Skill '{name}' not found.")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))