# 📋 Google ADK 2.x Foundations Cheatsheet (`google-adk-basics`)

> **Theme:** Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference

---

## 1. Core `google.adk` 2.x Primitives & Scoped State Prefixes

| Primitive / Pattern | Import Path (`google-adk 2.12+`) | Key Usage Rule |
| :--- | :--- | :--- |
| **`Agent` / `LlmAgent`** | `from google.adk.agents import Agent` | Default `model="gemini-3.8-flash"` (or `"gemini-4-argon"` for complex reasoning); always provide a clear `description` when used as a sub-agent. |
| **`FunctionTool` & `ToolContext`** | `from google.adk.tools import ToolContext` | Type-annotate every tool parameter and include a docstring explaining when the LLM should invoke the tool. |
| **Session-Scoped State (`state["key"]`)** | `tool_context.state["cart_items"] = ...` | Persists only within the current `session_id`. |
| **User-Scoped State (`state["user:key"]`)** | `tool_context.state["user:preferred_tier"] = ...` | Persists across **all** sessions belonging to the same `user_id` within the `SessionService`. |
| **App-Scoped State (`state["app:key"]`)** | `tool_context.state["app:feature_flags"] = ...` | Shared globally across all users and sessions of the `app_name`. |
| **Turn-Scoped Ephemeral State (`state["temp:key"]`)** | `tool_context.state["temp:raw_chunk"] = ...` | Discarded automatically at the end of the current invocation turn; never persisted to database storage. |
| **`InMemoryRunner` Execution** | `from google.adk.runners import InMemoryRunner` | Always `await runner.session_service.create_session(...)` before calling `runner.run_async(...)`. |
