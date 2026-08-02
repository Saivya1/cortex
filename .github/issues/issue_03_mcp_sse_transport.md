# Advanced Feature: Implement SSE (Server-Sent Events) Transport for MCP Engine

**Label:** `architecture`, `mcp`, `advanced`  
**Difficulty:** Advanced / High Impact  

### 🚀 Goal
Extend `cortex/mcp/client.py` to support remote Model Context Protocol (MCP) servers communicating over HTTP SSE (Server-Sent Events) in addition to local Stdio processes.

### 📝 Technical Specification
- Update `cortex/mcp/client.py` to parse `"url"` transport field in `~/.cortex/mcp_servers.json`
- Establish SSE connection to fetch tool definitions asynchronously
- Handle tool execution requests by posting JSON-RPC 2.0 payloads to the remote endpoint
