# Lesson `l05_1`: Local MCP over Stdio

> **Estimated time:** 25 min | **Level:** Beginner (L100 to L200) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.02 (live) | **Google Cloud services:** Vertex AI

## Why This Matters

Copying bespoke Python tool functions across every agent repository forces teams to re-implement validation, schemas, and error handling repeatedly. Older samples also relied on flaky third-party weather endpoints and deprecated `MCPToolset` imports while forgetting to close spawned stdio child processes, leaking orphan Python workers on every run.

This lesson builds a deterministic **TheLook Local Catalog FastMCP server** (`server.py`) communicating over standard input/output (`stdio`) through ADK 2.15's camelCase **`McpToolset`** and **`StdioConnectionParams`**, with guaranteed subprocess cleanup via `await toolset.close()`.

## Learning Objectives

1. Author a local **Model Context Protocol (`2026-07-28`)** tool server with `mcp.server.fastmcp.FastMCP` exposing typed TheLook category benchmarks over `transport="stdio"`.
2. Connect an `LlmAgent` to a local subprocess server via camelCase `McpToolset` and `StdioConnectionParams(server_params=StdioServerParameters(...))`.
3. Restrict exposed server tools dynamically with `tool_filter=[...]` without modifying server code.
4. Terminate stdio child processes cleanly inside `try ... finally: await toolset.close()`.

## Intuition First

- **What it does:** `McpToolset` launches `server.py` as a child process over stdin/stdout pipes, negotiates capabilities with JSON-RPC 2.0 (`tools/list`), converts each discovered MCP tool into a Gemini function declaration, and dispatches `tools/call` whenever the model requests a tool.
- **Why you care:** Even in `--offline` CI mode (`ScriptedLlm`), `StdioConnectionParams` spawns the real local `server.py` subprocess—so your agent exercises genuine MCP discovery, argument serialization, tool execution, and subprocess teardown with zero external network calls.
- **Knob to turn:** Use `tool_filter=[...]` to expose only least-privilege tools to a given agent, and set `timeout=15.0` so stalled child processes fail predictably rather than hanging CI.
- **Python intuition:**
  ```python
  # illustrative
  params = StdioConnectionParams(server_params=StdioServerParameters(command=sys.executable, args=["-B", "server.py"]), timeout=15.0)
  toolset = McpToolset(connection_params=params, tool_filter=["list_thelook_categories"])
  ```
- **Worked example:** Discovering 2 local MCP tools over stdio adds ~65 ms of local pipe round-trip latency and ~120 schema tokens (~`\$0.00009` on `gemini-3.8-flash`), while keeping TheLook benchmark lookups 100% deterministic with zero external API outages.
- **Go deeper:** Explore protocol fundamentals in [MCP and A2A](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb).

## Architecture

```mermaid
sequenceDiagram
    participant U as Analyst Prompt
    participant A as thelook_stdio_mcp_analyst<br/>(McpToolset)
    participant S as FastMCP server.py<br/>(stdio child process)
    U->>A: "Outerwear & Coats margin target and SLA?"
    A->>S: JSON-RPC initialize + tools/list
    S-->>A: list_thelook_categories, get_category_benchmark
    A->>S: tools/call get_category_benchmark("Outerwear & Coats")
    S-->>A: target_gross_margin_pct=44.0, return_rate_sla_pct=11.0
    A-->>U: "44.0% target gross margin and <= 11.0% return-rate SLA"
    Note over A,S: finally: await toolset.close() terminates child process
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m04_state_sessions_artifacts/l04_4_artifacts_on_cloud_storage/agent.py
+++ m05_model_context_protocol/l05_1_local_mcp_stdio/agent.py
@@ -1,31 +1,36 @@
-"""TheLook document analyst using load_artifacts and SaveFilesAsArtifactsPlugin on App."""
+"""TheLook analyst connected to a local FastMCP stdio server via camelCase McpToolset."""
 
 from __future__ import annotations
 
 import os
+import sys
+from pathlib import Path
 
 from google.adk.agents import LlmAgent
-from google.adk.apps import App
-from google.adk.plugins import SaveFilesAsArtifactsPlugin
-from google.adk.tools import load_artifacts
+from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
+from mcp import StdioServerParameters
 
 DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
+SERVER_SCRIPT = Path(__file__).resolve().parent / "server.py"
+
+toolset = McpToolset(
+    connection_params=StdioConnectionParams(
+        server_params=StdioServerParameters(
+            command=sys.executable,
+            args=["-B", str(SERVER_SCRIPT)],
+        ),
+        timeout=15.0,
+    )
+)
 
 root_agent = LlmAgent(
-    name="thelook_artifact_analyst",
+    name="thelook_stdio_mcp_analyst",
     model=DEFAULT_MODEL,
-    description="TheLook analyst loading versioned GCS briefs via load_artifacts and App plugins.",
+    description="TheLook analyst querying local catalog benchmarks over MCP stdio.",
     instruction=(
-        "You are the TheLook document analyst.\n"
-        "Always call `load_artifacts` to inspect staged quarterly briefs or user-uploaded "
-        "attachments before answering target-margin, shipping, or SLA questions.\n"
-        "Quote exact percentages and dollar thresholds verbatim from the loaded artifact."
+        "You are the TheLook catalog benchmark analyst connected to a local FastMCP "
+        "stdio server. Call `list_thelook_categories` or `get_category_benchmark` to "
+        "retrieve exact margin targets and return-rate SLAs before replying."
     ),
-    tools=[load_artifacts],
+    tools=[toolset],
 )
-
-app = App(
-    name="l04_4_artifacts_on_cloud_storage",
-    root_agent=root_agent,
-    plugins=[SaveFilesAsArtifactsPlugin()],
-)
```
<!-- adk-lesson-diff:end -->

- Transitions from Module 04's `App` + `load_artifacts` container to Module 05's protocol-driven `McpToolset` over local stdio.
- Replaces legacy external weather lookups with deterministic local `server.py` FastMCP tools serving TheLook catalog benchmarks.
- Uses non-deprecated camelCase `McpToolset` from `google.adk.tools.mcp_tool`.

## Code Walkthrough

`server.py` defines two deterministic FastMCP tools over `stdio` with zero network dependencies:

```python
mcp = FastMCP("TheLook Local Catalog MCP")


@mcp.tool()
def list_thelook_categories() -> list[str]:
    """Return the sorted list of supported TheLook apparel categories."""
    return sorted(CATEGORY_BENCHMARKS)


@mcp.tool()
def get_category_benchmark(category: str) -> dict[str, object]:
    """Return target gross margin, return-rate SLA, and AOV for a TheLook category."""
    cleaned = category.strip()
    for name, payload in CATEGORY_BENCHMARKS.items():
        if name.lower() == cleaned.lower():
            return dict(payload)
    return {
        "error": f"Unknown TheLook category: {category!r}",
        "available": sorted(CATEGORY_BENCHMARKS),
    }
```

`agent.py` wires `StdioConnectionParams` into camelCase `McpToolset`:

```python
SERVER_SCRIPT = Path(__file__).resolve().parent / "server.py"

toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable,
            args=["-B", str(SERVER_SCRIPT)],
        ),
        timeout=15.0,
    )
)

root_agent = LlmAgent(
    name="thelook_stdio_mcp_analyst",
    model=DEFAULT_MODEL,
    description="TheLook analyst querying local catalog benchmarks over MCP stdio.",
    instruction=(
        "You are the TheLook catalog benchmark analyst connected to a local FastMCP "
        "stdio server. Call `list_thelook_categories` or `get_category_benchmark` to "
        "retrieve exact margin targets and return-rate SLAs before replying."
    ),
    tools=[toolset],
)
```

In `demo.py`, `run_stdio_mcp_turn` guarantees clean subprocess shutdown via `finally: await lesson_agent.toolset.close()`.

## Run It

```bash
# Live default (Vertex AI + real local FastMCP stdio server)
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_1_local_mcp_stdio/demo.py

# Deterministic offline CI mode (ScriptedLlm + real local FastMCP stdio subprocess!)
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_1_local_mcp_stdio/demo.py --offline

# Interactive ADK Web UI (loopback only)
uv run --directory workshops/google-adk-basics adk web --host 127.0.0.1 --port 8000 .
```

## Break-It

Stage 5 (`break_it` in `demo.py`) verifies two operational invariants:

1. Querying `get_category_benchmark("NonExistentCategory")` returns a structured `{"error": ..., "available": [...]}` payload rather than throwing an unhandled exception.
2. Wrapping `server.py` with `tool_filter=["list_thelook_categories"]` hides `get_category_benchmark` from `await filtered.get_tools()`, and `await filtered.close()` exits with zero lingering child processes.

## Cost and Cleanup

- **Guardrails:** `RunConfig(max_llm_calls=12)` caps Vertex AI turns (`gemini-3.8-flash`: \$0.75 / 1M input, \$3.75 / 1M output).
- **Cloud footprint:** Zero cloud resources created; local stdio child process closes in `finally:`.
- **Ledger check:** `python3 workshops/google-adk-basics/infra/teardown.py --dry-run`.

## Exercise

Open `exercise.py` and implement `build_filtered_stdio_toolset(server_script, allowed_tools)` using camelCase `McpToolset`, `StdioConnectionParams`, and `tool_filter`.

```bash
# Starter stub raises NotImplementedError until implemented
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_1_local_mcp_stdio/exercise.py

# Verify against the reference solution offline
uv run --directory workshops/google-adk-basics python m05_model_context_protocol/l05_1_local_mcp_stdio/solution.py --offline
```

## Builds On and Next

- **Builds On:** [Lesson `l04_4`: Artifacts on Cloud Storage](../../m04_state_sessions_artifacts/l04_4_artifacts_on_cloud_storage/README.md)
- **Next:** [Lesson `l05_2`: Remote MCP on Cloud Run (Streamable HTTP)](../l05_2_remote_mcp_on_cloud_run/README.md)
- **Module Home:** [Module 05 — Model Context Protocol (MCP)](../README.md)

## Official Documentation

- [ADK MCP Tools (McpToolset) Guide](https://adk.dev/tools-custom/mcp-tools/)
- [Model Context Protocol Specification (2026-07-28)](https://modelcontextprotocol.io/specification/2026-07-28)
- [Model Context Protocol Architecture Specification](https://modelcontextprotocol.io/specification/2026-07-28/architecture)

## Go Deeper

- [MCP and A2A Notebook](../../../../learning/16-agents-and-tool-use/05_mcp_and_a2a.ipynb)
- [Tools and Function Calling Notebook](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)
- **See Also:** [ADK Tools Showcase Demo](../../../../demos/adk-tools-showcase/README.md)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
