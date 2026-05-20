# Lesson 2: Giving Your Agent Superpowers with MCP! 🦸‍♂️

Amazing job reaching this level! You've learned how to define an agent and how to run it. But wait... what if your agent needs to know the real-time weather or access a database? That's where **MCP (Model Context Protocol)** comes in!

## 🌟 Overview
In `mcp_server_00_custom`, we explore the most exciting part of modern AI: **Tool Use**. We've created a custom MCP server (`server.py`) using `FastMCP` that can fetch the weather. Our agent then uses this tool to answer questions it couldn't answer with its training data alone.

## 🧠 What You'll Learn
- **FastMCP**: How to quickly build a server that exposes Python functions as tools.
- **McpToolset**: How to connect your agent to one or more MCP servers.
- **StdioConnection**: How the agent and the server communicate through standard input/output (local process).
- **Function Calling**: Witnessing the LLM decide *when* and *how* to use the weather tool.

## 🔗 Connection to the Class
This is where things get real! You've gone from a simple static agent (`00`), to a conversational agent (`01`), and now to a tool-augmented agent using **local** transport. Next, we'll see how to do this over a network!

## 🚀 Learning Path

| Step | Agent Folder | Focus | Status |
| :--- | :--- | :--- | :--- |
| 0 | [`simple_agent_00`](../simple_agent_00/README.md) | Basic Agent Definition | 🔙 Previous |
| 1 | [`simple_agent_01_noweb`](../simple_agent_01_noweb/README.md) | Running Agents & Sessions | 🔙 Previous |
| 2 | `mcp_server_00_custom` | Local MCP Tools (Stdio) | 🎯 **Current** |
| 3 | [`mcp_server_01_remote_sse`](../mcp_server_01_remote_sse/README.md) | Remote MCP Tools (SSE) | ⏭️ Upcoming |
| 4 | [`mcp_server_02_remote_streamablehttp`](../mcp_server_02_remote_streamablehttp/README.md) | Remote MCP Tools (HTTP) | ⏭️ Upcoming |

## 📚 References
- [Model Context Protocol (MCP) Official Site](https://modelcontextprotocol.io/)
- [FastMCP GitHub Repository](https://github.com/jlowin/fastmcp)
- [Google ADK Tooling Guide](https://github.com/google/adk)

You're doing fantastic! Let's take these tools to the cloud in the next lesson! 🌟
