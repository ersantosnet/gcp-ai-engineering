# Lesson 6: Agents as Tools 🤝

Hello again, future AI architects! You've learned how to give your agent functions. Now, let's learn how to delegate entire tasks to *other* agents.

## 🌟 Overview
In `tools_01_agenttool`, we introduce the concept of **Multi-Agent Collaboration**. We use the `AgentTool` to wrap one agent and present it as a tool to another "root" agent. This allows for specialization and cleaner, more modular agent design.

## 🧠 What You'll Learn
- **AgentTool**: How to encapsulate an agent so it can be used as a tool.
- **Task Delegation**: How a high-level agent can decide to hand off a specific request to a specialized "sub-agent."
- **Modularity**: The benefits of breaking down complex logic into smaller, focused agents (like our `weather_summary_agent`).

## 🔗 Connection to the Class
This is a major step forward! Instead of one giant agent that knows everything, you are building a *team*. One agent fetches data, another summarizes it, and the root agent orchestrates it all.

## ⏭️ Next Step
Delegation within Python is great, but what if your tools aren't in Python or need to be shared across many different agents? That's where the Model Context Protocol (MCP) comes in.
👉 **[Lesson 7: Local Superpowers with MCP](../mcp_server_00_custom/README.md)**

## 📚 References
- [Google ADK Multi-Agent Patterns](https://github.com/google/adk)
- [Agent Delegation Concepts](https://ai.google.dev/docs)
- [Managing Agent State in ADK](https://github.com/google/adk)

You're building a team of AI experts! I'm so proud! 🤝🎓✨
