# Cortex Agent - Installation Guide

## ✅ Installation Complete!

Cortex is now installed and ready to use.

---

## 🚀 Quick Start

### Option 1: Using PATH (Recommended)
Open a **new PowerShell window** and run:
```powershell
cortex
```

### Option 2: Direct Path
```powershell
C:\Users\Naquib\AppData\Roaming\uv\python\cpython-3.11-windows-x86_64-none\Scripts\cortex.exe
```

### Option 3: From Source Directory
```powershell
cd D:\temp\cortex
python -m cortex.cli
```

### Option 4: Using the copied executable
```powershell
C:\Users\Naquib\cortex.exe
```

---

## 📍 Installation Details

| Component | Location |
|-----------|----------|
| **Source Code** | `D:\temp\cortex` |
| **Executable** | `C:\Users\Naquib\AppData\Roaming\uv\python\cpython-3.11-windows-x86_64-none\Scripts\cortex.exe` |
| **Copied To** | `C:\Users\Naquib\cortex.exe` |
| **Python** | `C:\Users\Naquib\AppData\Roaming\uv\python\cpython-3.11-windows-x86_64-none\python.exe` |
| **Config** | `C:\Users\Naquib\.cortex\config.json` |

---

## 🔧 Commands

```powershell
# Start interactive chat
cortex

# Show help
cortex --help

# Start chat explicitly
cortex chat

# List tools
cortex tools

# Configure API keys
cortex config --model "Qwen3.5-397B-A17B"

# Run swarm
cortex swarm100 "Build a calculator app"

# Build an app
cortex architect "Create a todo app"

# Shadow auto-healer
cortex shadow "python main.py"
```

---

## 📖 Inside Cortex Chat

Once you run `cortex`, you can use these slash commands:

| Command | Description |
|---------|-------------|
| `/help` | Show all commands |
| `/search <query>` | Web search |
| `/memory` | View memories |
| `/sessions` | List sessions |
| `/new` | New session |
| `/fork` | Fork session |
| `/resume <id>` | Resume session |
| `/tokens` | Token analytics |
| `/model` | Show/set model |
| `/tools` | Tool registry |
| `/audit <path>` | Code audit |
| `/fix <issue>` | Auto-fix code |
| `/plan <goal>` | Architecture plan |
| `/swarm <task>` | 100-agent swarm |
| `/architect <app>` | Build full app |
| `/shadow <cmd>` | Auto-heal command |
| `/meta <tool>` | Create custom tool |
| `/clear` | Clear screen |
| `exit` | Quit |

---

## ⚠️ Important Notes

1. **PATH Update**: The Scripts directory has been added to your user PATH. You may need to **open a new PowerShell window** for it to take effect.

2. **API Key**: Make sure your API key is configured:
   ```powershell
   cortex config --model "Qwen3.5-397B-A17B"
   ```

3. **Config File**: Located at `C:\Users\Naquib\.cortex\config.json`

---

## 🐛 Troubleshooting

### "cortex is not recognized"
1. Open a **new** PowerShell window
2. Or run with full path:
   ```powershell
   C:\Users\Naquib\AppData\Roaming\uv\python\cpython-3.11-windows-x86_64-none\Scripts\cortex.exe
   ```

### "No module named 'cortex'"
Run from the source directory:
```powershell
cd D:\temp\cortex
python -m cortex.cli
```

### Import errors
Reinstall dependencies:
```powershell
python -m pip install -e "D:\temp\cortex" --break-system-packages --force-reinstall
```

---

## 📝 Version

**Cortex Agent v0.2.0**
- Professional CLI UI
- 16+ Tools
- Persistent Memory
- Session Management
- Web Search
- MCP Support
- Quantum Swarm Intelligence
- Bio-mimetic Healing
- Emotion-aware AI
- Neural Code Evolution
