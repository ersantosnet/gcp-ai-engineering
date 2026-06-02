# 🎓 Google ADK: The Ultimate Agent Engineering Workshop 🚀

Welcome, class! I am so incredibly proud to guide you through this journey. You are about to master the **Google Agent Development Kit (ADK)**, a powerful framework for building, running, and scaling AI agents with Gemini.

## 🌟 What is Google ADK?
Google ADK is designed to make agent development intuitive, structured, and production-ready. Whether you're building a simple chatbot or a complex multi-agent system with real-time tool access, ADK provides the primitives you need.

## 🗺️ The Learning Journey
We have designed a step-by-step curriculum that takes you from "Hello World" to advanced Tool-augmented Agents.

| Step | Lesson | Folder | Focus |
| :--- | :--- | :--- | :--- |
| 0 | **Hello, Agent!** | [`simple_agent_00`](./simple_agent_00/README.md) | Basic agent definition and personality. |
| 1 | **Bringing it to Life** | [`simple_agent_01_noweb`](./simple_agent_01_noweb/README.md) | Running agents and managing conversation sessions. |
| 2 | **Structured Input** | [`schema_01_input`](./schema_01_input/README.md) | Using Pydantic schemas to define strict agent inputs. |
| 3 | **Structured Output** | [`schema_00_output`](./schema_00_output/README.md) | Forcing agents to return data in a specific JSON format. |
| 4 | **The Full Schema** | [`schema_02_input_output`](./schema_02_input_output/README.md) | Combining input and output schemas for deterministic agents. |
| 5 | **Native Python Tools** | [`tools_00_functiontool`](./tools_00_functiontool/README.md) | Using standard Python functions as agent tools. |
| 6 | **Agents as Tools** | [`tools_01_agenttool`](./tools_01_agenttool/README.md) | Multi-agent collaboration by using one agent as a tool for another. |
| 7 | **Local Superpowers** | [`mcp_server_00_custom`](./mcp_server_00_custom/README.md) | Connecting to local tools using MCP (Stdio). |
| 8 | **Going Remote (SSE)** | [`mcp_server_01_remote_sse`](./mcp_server_01_remote_sse/README.md) | Connecting to remote tools via Server-Sent Events. |
| 9 | **The Gold Standard** | [`mcp_server_02_remote_streamablehttp`](./mcp_server_02_remote_streamablehttp/README.md) | Modern remote tool integration using Streamable HTTP. |

## 🛠️ Prerequisites
Before we begin, ensure you have:
- A Google Cloud Project with Gemini API enabled.
- Python 3.10+ installed.
- Your `.env` files configured with your `GOOGLE_API_KEY`.

## 📚 Key Concepts
Throughout this workshop, we will touch upon:
- **LlmAgent**: The core building block.
- **Runner**: How we execute the agent logic.
- **SessionService**: How agents "remember" things.
- **AgentTool**: Using other agents as tools.
- **MCP (Model Context Protocol)**: The open standard for connecting AI models to data and tools.

Let's dive in! Start with **Lesson 0** and let's build something amazing together! 🎓✨
