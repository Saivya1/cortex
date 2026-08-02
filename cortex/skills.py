import os
from pathlib import Path
from typing import List, Dict, Any
from cortex.config import CONFIG_DIR
from cortex.tools.base import registry, ToolResult
from cortex.ui.display import console, play_sound

SKILLS_DIR = CONFIG_DIR / "skills"

class SkillManager:
    def __init__(self):
        SKILLS_DIR.mkdir(parents=True, exist_ok=True)

    def create_skill(self, name: str, description: str, instructions: str) -> Path:
        clean_name = name.lower().replace(" ", "_")
        file_path = SKILLS_DIR / f"{clean_name}.md"
        
        content = (
            f"# Skill: {name}\n"
            f"Description: {description}\n\n"
            f"## Instructions\n"
            f"{instructions}\n"
        )

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)

        return file_path

    def list_skills(self) -> List[Dict[str, str]]:
        SKILLS_DIR.mkdir(parents=True, exist_ok=True)
        skills = []
        for file in SKILLS_DIR.glob("*.md"):
            try:
                content = file.read_text(encoding="utf-8")
                first_line = content.splitlines()[0] if content else file.stem
                skills.append({
                    "name": file.stem,
                    "title": first_line.replace("# Skill:", "").strip(),
                    "path": str(file)
                })
            except Exception:
                pass
        return skills

    def get_skills_context(self) -> str:
        skills = self.list_skills()
        if not skills:
            return ""
        
        ctx_lines = ["\nAccrued Reusable Skills Library:"]
        for s in skills:
            ctx_lines.append(f"• Skill [{s['name']}]: {s['title']}")
        return "\n".join(ctx_lines)

skill_manager = SkillManager()

@registry.register(
    name="create_skill",
    description="Save a new reusable Markdown skill to Cortex's persistent skill library so it gets smarter over time.",
    parameters={
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Skill name (e.g. 'git_conflict_resolver')."},
            "description": {"type": "string", "description": "Short description of what the skill solves."},
            "instructions": {"type": "string", "description": "Step-by-step instructions or code templates for executing this skill."}
        },
        "required": ["name", "description", "instructions"]
    },
    is_dangerous=False
)
def create_skill(name: str, description: str, instructions: str) -> ToolResult:
    try:
        path = skill_manager.create_skill(name, description, instructions)
        return ToolResult(success=True, output=f"Successfully synthesized and saved skill '{name}' to {path}")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))

@registry.register(
    name="list_skills",
    description="List all persistent skills stored in Cortex's self-improving skill library.",
    parameters={"type": "object", "properties": {}, "required": []},
    is_dangerous=False
)
def list_skills() -> ToolResult:
    try:
        skills = skill_manager.list_skills()
        if not skills:
            return ToolResult(success=True, output="No custom skills saved yet. Cortex creates skills automatically as it solves complex tasks.")
        output = "\n".join(f"• [{s['name']}] {s['title']} ({s['path']})" for s in skills)
        return ToolResult(success=True, output=output)
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
