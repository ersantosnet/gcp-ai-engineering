# Lesson 6: Remote Tools with SSE 🌐

Welcome to Lesson 6! We are now moving beyond local processes. What if your tool server is running on a different machine or a cloud instance?

## 🌟 Overview
In `mcp_server_01_remote_sse`, we use **SSE (Server-Sent Events)** to communicate with our MCP server. This allows our agent to talk to a tool server over a network connection!

## 🧠 What You'll Learn
- **SSE Transport**: How to configure the MCP server to listen via HTTP/SSE.
- **SseConnectionParams**: How to point your ADK agent to a remote URL.
- **Legacy Knowledge**: Understanding why SSE was used, but also recognizing its limitations.

> ⚠️ **Teacher's Note:** While SSE is a valid transport, it is being phased out in favor of more robust methods. Pay close attention to the next lesson!

## 🔗 Connection to the Class
You've graduated from local Stdio to remote connections. This is the first step in building distributed agent systems. 

## ⏭️ Next Step
It's time for the final evolution! In the last lesson, we'll look at the modern standard for remote MCP: Streamable HTTP.
👉 **[Lesson 7: The Modern Standard - Streamable HTTP](../mcp_server_02_remote_streamablehttp/README.md)**

## 📚 References
- [MCP Transport: SSE](https://modelcontextprotocol.io/docs/concepts/transports#sse)
- [FastMCP Documentation](https://github.com/jlowin/fastmcp)
- [Google ADK SseConnectionParams](https://github.com/google/adk)

Keep pushing forward! One more step to mastery! 🚀
