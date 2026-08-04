# [AGENT/MESH]: Peer-to-Peer Subagent Communication & Priority Queue Matrix

### 🚀 Goal
Upgrade Cortex's subagent architecture from hierarchical master-slave invocation to a P2P Agent Mesh with async message queues, state persistence, and direct agent-to-agent channel routing.

### 📝 Technical Specification
- Implement `cortex/mesh.py` with thread-safe inter-agent message broker (`AgentMeshBroker`).
- Allow subagents to register topics and broadcast events without waiting for master polling loops.
- Support background heartbeat checks and persistent conversation checkpointing in SQLite (`~/.cortex/agent_mesh.db`).
