import os
import json
from pathlib import Path
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field

CONFIG_DIR = Path.home() / ".cortex"
CONFIG_FILE = CONFIG_DIR / "config.json"
HISTORY_FILE = CONFIG_DIR / "history.json"

class CortexConfig(BaseModel):
    gemini_api_key: Optional[str] = Field(default=None)
    openai_api_key: Optional[str] = Field(default=None)
    openrouter_api_key: Optional[str] = Field(default=None)
    openrouter_base_url: str = Field(default="https://openrouter.ai/api/v1")
    custom_api_key: Optional[str] = Field(default=None)
    custom_base_url: str = Field(default="https://api.iamhc.cn/v1")
    default_provider: str = Field(default="custom")  # custom, gemini, openrouter, openai, ollama
    default_model: str = Field(default="gpt-4o-mini")
    ollama_base_url: str = Field(default="http://localhost:11434")
    auto_approve: bool = Field(default=False)
    system_prompt_extra: Optional[str] = Field(default=None)

def load_config() -> CortexConfig:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    
    config_data: Dict[str, Any] = {}
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                config_data = json.load(f)
        except Exception:
            pass
            
    # Env overrides
    if os.getenv("GEMINI_API_KEY"):
        config_data["gemini_api_key"] = os.getenv("GEMINI_API_KEY")
    if os.getenv("OPENROUTER_API_KEY"):
        config_data["openrouter_api_key"] = os.getenv("OPENROUTER_API_KEY")
    if os.getenv("OPENAI_API_KEY"):
        config_data["openai_api_key"] = os.getenv("OPENAI_API_KEY")
    if os.getenv("CUSTOM_API_KEY"):
        config_data["custom_api_key"] = os.getenv("CUSTOM_API_KEY")
        
    return CortexConfig(**config_data)

def save_config(config: CortexConfig) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config.model_dump(), f, indent=2)
