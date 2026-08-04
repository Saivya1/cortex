<div align="center">

<img src="assets/cortex_avatar.png" alt="Cortex Agent Avatar" width="220" style="border-radius: 50%; box-shadow: 0 8px 30px rgba(255, 120, 0, 0.3); margin-bottom: 15px;" />

# ⚡ Cortex

### Autonomous AI Terminal Agent Engine

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-blue?style=for-the-badge&logo=python&logoColor=white" alt="Python Version" />
  <img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge" alt="License" />
  <img src="https://img.shields.io/badge/PRs-Welcome-brightgreen?style=for-the-badge" alt="PRs Welcome" />
  <img src="https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-orange?style=for-the-badge" alt="OS Platform" />
</p>

<p align="center">
  <code><b>Contract Address (CA):</b> 5R9Ho2DapByoQdtBMFyZGu65rrsCQpibWTAWQLrgpump</code>
</p>

<br />

<p align="center">
  <a href="https://github.com/codexbt/cortex">
    <img src="demo.gif" alt="Cortex Interactive Terminal Demo" width="90%" style="border-radius: 10px; box-shadow: 0 8px 30px rgba(0,0,0,0.5);" />
  </a>
</p>

</div>

---

## ⚡ Overview

**Cortex** is a high-performance, open-source autonomous AI terminal agent engine designed for native operating system automation, intelligent tool synthesis, and zero copy-paste developer workflows.

It operates directly inside your local environment—executing terminal commands, synthesizing custom Python tools on-the-fly, analyzing codebases using AST symbol navigation, and deploying multi-agent parallel swarms.

```
cortex • DeepSeek-V4-Pro (custom) • session: default • d:\workspace
────────────────────────────────────────────────────────────────────────────

⏺ execute_command(command="git status")
  ╵ On branch main
  ╵ Your branch is up to date with 'origin/main'.

● Cortex
I have inspected your local repository. Everything is up to date and clean.
```

---

## 🔥 Key Features

- 🧬 **Self-Evolving Tool Creator (`cortex meta`)**: Dynamically writes, compiles, and registers custom Python tools on-the-fly when faced with missing capabilities.
- 🐙 **GitHub Autonomous Dev (`cortex github`)**: Clones repositories, analyzes issue specs, applies code fixes, runs tests, and submits Pull Requests automatically.
- 🐝 **Multi-Agent Swarm Matrix (`cortex swarm`)**: Deploys 100 parallel sub-agents (Architect, Coder, Security Auditor, Tester) simultaneously inside your terminal workspace.
- 🔌 **Model Context Protocol (MCP) Support**: Connects to external MCP servers (`~/.cortex/mcp_servers.json`) via Stdio/SSE to fetch dynamic tool schemas.
- 🧩 **AST Symbol Navigator**: Parses Abstract Syntax Tree structures across Python, TypeScript, and JavaScript codebases to locate symbols and definitions instantly.
- 🧠 **Automatic Memory Consolidation**: Summarizes session histories into long-term vector facts and high-speed SQLite FTS5 full-text search indexes.
- 🛡️ **Interactive Safety & Sandboxing**: Prompts for user confirmation before executing mutating actions, with optional Docker container sandboxed execution.

---

## 🚀 Quick Start

### Installation

```bash
# Clone repository
git clone https://github.com/codexbt/cortex.git
cd cortex

# Install dependencies and setup package
pip install -e .
```

### Configuration

Copy `.env.example` to `.env` and fill in your API keys:

```bash
# Create local environment configuration
cp .env.example .env
```

Or configure via CLI:

```bash
cortex config --openrouter-key "YOUR_API_KEY" --model "DeepSeek-V4-Pro"
```

### Usage

```bash
# Start interactive REPL
cortex

# Execute direct command
cortex run "Inspect disk usage and list top 5 memory-heavy processes" -y

# Deploy multi-agent swarm
cortex swarm "Build a REST API in FastAPI with SQLite and unit tests"
```

---

## 🛠️ Slash Commands Reference

Type `/` inside the interactive terminal to trigger live dropdown autocompletion:

| Command | Description |
| :--- | :--- |
| `/audit <path>` | Perform deep security, bug, and code quality audit |
| `/fix <issue>` | Interactively diagnose, patch, and re-test code |
| `/plan <goal>` | Generate technical architecture implementation plan |
| `/swarm <task>` | Deploy parallel multi-agent matrix |
| `/architect <app>` | Build full-stack application & launch local dev server |
| `/shadow <cmd>` | Monitor command execution & auto-heal errors in-place |
| `/meta <tool>` | Synthesize custom Python tool dynamically |
| `/mcp` | List configured Model Context Protocol servers |
| `/symbols` | Parse source file AST symbols and definitions |
| `/skills` | Manage persistent reusable Markdown skills |
| `/gateway` | Control Omni-Channel HTTP/Telegram/Discord gateway daemon |
| `/fts <query>` | Search SQLite FTS5 full-text memory index |
| `/tools` | Display active Tool Registry |

---

## 🤝 Contributing

Contributions are welcome! Please check out [CONTRIBUTING.md](CONTRIBUTING.md) to learn how to add custom tools in under 10 lines of code.

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
