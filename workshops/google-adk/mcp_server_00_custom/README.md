# Lesson 5: Giving Your Agent Superpowers with MCP! 🦸‍♂️

Amazing job reaching this level! You've learned how to define an agent and how to run it with structured data. But wait... what if your agent needs to know the real-time weather? That's where **MCP (Model Context Protocol)** comes in!

## 🌟 Overview
In `mcp_server_00_custom`, we explore **Tool Use**. We've created a custom MCP server (`server.py`) using `FastMCP` that can fetch the weather. Our agent then uses this tool to answer questions it couldn't answer otherwise.

## 🧠 What You'll Learn
- **FastMCP**: How to quickly build a server that exposes Python functions as tools.
- **McpToolset**: How to connect your agent to one or more MCP servers.
- **StdioConnection**: How the agent and the server communicate through standard input/output (local process).
- **Function Calling**: Witnessing the LLM decide *when* and *how* to use the weather tool.

## 🔗 Connection to the Class
This is where things get real! You've gone from static agents to tool-augmented agents using **local** transport. 

## ⏭️ Next Step
Local tools are great, but what if your tools are in the cloud? Next, we'll learn how to connect to remote tool servers using Server-Sent Events (SSE).
👉 **[Lesson 6: Remote Tools with SSE](../mcp_server_01_remote_sse/README.md)**

## 📚 References
- [Model Context Protocol (MCP) Official Site](https://modelcontextprotocol.io/)
- [FastMCP GitHub Repository](https://github.com/jlowin/fastmcp)
- [Google ADK Tooling Guide](https://github.com/google/adk)

You're doing fantastic! Let's take these tools to the cloud! 🌟
