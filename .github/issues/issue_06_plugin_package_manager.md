# [PLUGIN/REGISTRY]: Cortex Plugin & Skill Package Manager (`cortex plugin install`)

### 🚀 Goal
Build a CLI plugin & skill package manager allowing developers to publish, discover, install, and update custom Cortex tools, skills, and prompt templates directly from GitHub repositories.

### 📝 Technical Specification
- Add `cortex plugin install <github_url>` command.
- Clone plugin package into `~/.cortex/plugins/<name>/` and load registered tools/skills automatically.
- Provide `cortex plugin list` and `cortex plugin remove` CLI commands.
- Add manifest format `plugin.json` declaring name, version, tools, and dependencies.
