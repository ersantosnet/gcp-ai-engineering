# Lesson 3: Remote Tools with SSE 🌐

Welcome to Lesson 3! We are now moving beyond local processes. What if your tool server is running on a different machine or a cloud instance?

## 🌟 Overview
In `mcp_server_01_remote_sse`, we use **SSE (Server-Sent Events)** to communicate with our MCP server. This allows our agent to talk to a tool server over a network connection!

## 🧠 What You'll Learn
- **SSE Transport**: How to configure the MCP server to listen via HTTP/SSE.
- **SseConnectionParams**: How to point your ADK agent to a remote URL.
- **Legacy Knowledge**: Understanding why SSE was used, but also recognizing its limitations.

> ⚠️ **Teacher's Note:** While SSE is a valid transport, it is being phased out in favor of more robust methods. Pay close attention to the next lesson!

## 🔗 Connection to the Class
You've graduated from local Stdio (`02`) to remote connections. This is the first step in building distributed agent systems. In the final lesson, we will look at the modern standard for remote MCP.

## 🚀 Learning Path

| Step | Agent Folder | Focus | Status |
| :--- | :--- | :--- | :--- |
| 0 | [`simple_agent_00`](../simple_agent_00/README.md) | Basic Agent Definition | 🔙 Previous |
| 1 | [`simple_agent_01_noweb`](../simple_agent_01_noweb/README.md) | Running Agents & Sessions | 🔙 Previous |
| 2 | [`mcp_server_00_custom`](../mcp_server_00_custom/README.md) | Local MCP Tools (Stdio) | 🔙 Previous |
| 3 | `mcp_server_01_remote_sse` | Remote MCP Tools (SSE) | 🎯 **Current** |
| 4 | [`mcp_server_02_remote_streamablehttp`](../mcp_server_02_remote_streamablehttp/README.md) | Remote MCP Tools (HTTP) | ⏭️ Upcoming |

## 📚 References
- [MCP Transport: SSE](https://modelcontextprotocol.io/docs/concepts/transports#sse)
- [FastMCP Documentation](https://github.com/jlowin/fastmcp)
- [Google ADK SseConnectionParams](https://github.com/google/adk)

Keep pushing forward! One more step to mastery! 🚀
