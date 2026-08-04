from cortex.tools.base import registry, ToolResult, Tool
import cortex.tools.shell
import cortex.tools.file_ops
import cortex.tools.system_info
from cortex.tools.meta_creator import load_custom_tools
import cortex.tools.github_ops
import cortex.tools.ast_search
import cortex.tools.sandbox
import cortex.tools.browser_automation
import cortex.tools.diff_editor
import cortex.tools.file_watcher
import cortex.tools.vision
import cortex.tools.discord
import cortex.tools.deep_research
import cortex.tools.audio_transcribe
import cortex.tools.google_workspace
import cortex.tools.pm_sync
import cortex.tools.cli_db

# Automatically load any dynamic self-evolving tools from ~/.cortex/custom_tools/
load_custom_tools()

__all__ = ["registry", "ToolResult", "Tool"]
