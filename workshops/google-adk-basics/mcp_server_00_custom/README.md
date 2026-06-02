# Lesson 7: Local Superpowers with MCP! 🦸‍♂️

Amazing job reaching this level! You've learned how to define an agent, run it with structured data, and even create a team of agents. But what if your agent needs to interact with tools written in other languages or shared across different platforms? That's where **MCP (Model Context Protocol)** comes in!

## 🌟 Overview
In `mcp_server_00_custom`, we explore **Advanced Tool Use** via MCP. We've created a custom MCP server (`server.py`) using `FastMCP`. Our agent then uses this protocol to connect to the weather service in a standardized, language-agnostic way.

## 🧠 What You'll Learn
- **FastMCP**: How to quickly build a server that exposes Python functions as tools via the MCP protocol.
- **McpToolset**: How to connect your agent to one or more MCP servers.
- **StdioConnection**: How the agent and the server communicate through standard input/output (local process).
- **Function Calling**: Witnessing the LLM decide *when* and *how* to use the MCP tool.

## 🔗 Connection to the Class
You've gone from internal Python functions and agent delegation to a standardized protocol for tool communication. 

## ⏭️ Next Step
Local tools are great, but what if your tools are in the cloud? Next, we'll learn how to connect to remote tool servers using Server-Sent Events (SSE).
👉 **[Lesson 8: Remote Tools with SSE](../mcp_server_01_remote_sse/README.md)**

## 📚 References
- [Model Context Protocol (MCP) Official Site](https://modelcontextprotocol.io/)
- [FastMCP GitHub Repository](https://github.com/jlowin/fastmcp)
- [Google ADK Tooling Guide](https://github.com/google/adk)

You're doing fantastic! Let's take these tools to the cloud! 🌟
