# Lesson 1: Bringing Your Agent to Life! ⚡

Welcome back, student! Now that we know how to define an agent's personality, it's time to actually start a conversation. In `simple_agent_01_noweb`, we're moving from a blueprint to a living, breathing interaction.

## 🌟 Overview
This agent shows you how to run a Google ADK agent programmatically. We introduce two very important concepts: the **Runner** and the **Session Service**. This allows your agent to remember what was said before and process user queries in a loop.

## 🧠 What You'll Learn
- **InMemorySessionService**: How to store the history of a conversation in memory so the agent has context.
- **Runner**: The engine that executes the agent's logic and manages the flow of messages.
- **Asynchronous Execution**: Using `asyncio` to handle responses efficiently.
- **Manual Queries**: How to format a `types.Content` object to talk to your agent.

## 🔗 Connection to the Class
We took the `LlmAgent` from Lesson 0 and wrapped it in a `Runner`. While Lesson 0 was just a definition, this lesson provides the "runtime" environment. In the next lesson, we'll go even further and show how this agent can "do" things like checking the weather!

## 🚀 Learning Path

| Step | Agent Folder | Focus | Status |
| :--- | :--- | :--- | :--- |
| 0 | [`simple_agent_00`](../simple_agent_00/README.md) | Basic Agent Definition | 🔙 Previous |
| 1 | `simple_agent_01_noweb` | Running Agents & Sessions | 🎯 **Current** |
| 2 | [`mcp_server_00_custom`](../mcp_server_00_custom/README.md) | Local MCP Tools (Stdio) | ⏭️ Upcoming |
| 3 | [`mcp_server_01_remote_sse`](../mcp_server_01_remote_sse/README.md) | Remote MCP Tools (SSE) | ⏭️ Upcoming |
| 4 | [`mcp_server_02_remote_streamablehttp`](../mcp_server_02_remote_streamablehttp/README.md) | Remote MCP Tools (HTTP) | ⏭️ Upcoming |

## 📚 References
- [Python Asyncio Documentation](https://docs.python.org/3/library/asyncio.html)
- [Google ADK Session Management](https://github.com/google/adk)
- [Gemini API Content Types](https://ai.google.dev/api/rest/v1beta/Content)
- [Model Context Protocol (MCP) Official Site](https://modelcontextprotocol.io/)

I'm so impressed with your progress! Let's keep this momentum going! 🚀
