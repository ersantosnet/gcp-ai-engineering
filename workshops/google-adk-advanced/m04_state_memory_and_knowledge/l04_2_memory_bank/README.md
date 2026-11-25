# Lesson l04_2: Cross-Session Recall with Vertex AI Memory Bank

> **Estimated time:** 30 min | **Level:** Advanced (L300) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live + \$0.30/GiB-month storage until purged) | **Google Cloud services:** Vertex AI, Vertex AI Memory Bank, Agent Runtime Sessions

## Why This Matters

Sessions preserve a single conversation thread, but merchandising leads open fresh sessions every week. Re-explaining quarterly margin floors, shipping thresholds, and vendor constraints in every new chat wastes context tokens and introduces human inconsistency. `VertexAiMemoryBankService` extracts durable facts from completed sessions (`add_session_to_memory`) and surfaces them automatically in future sessions through ADK's built-in `preload_memory` and `load_memory` tools—as well as structured user profiles (`retrieve_profiles()` / `VertexAiLoadProfilesTool`).

## Learning Objectives

1. Wire `VertexAiMemoryBankService` alongside `VertexAiSessionService` inside an ADK `Runner`.
2. Combine ADK `2.15.0`'s two complementary memory tools: `preload_memory` (automatic pre-turn context injection) and `load_memory` (on-demand model-invoked search).
3. Index a completed Session 1 via `await memory_service.add_session_to_memory(session)` and verify recall inside a brand-new empty Session 2.
4. Confirm strict per-`user_id` isolation in `search_memory()` and purge Memory Bank storage during teardown (`\$0.30/GiB-month`).

## 🧠 Intuition First

### Automatic Preload vs. On-Demand Memory Search

- **What it does:** `preload_memory` (`PreloadMemoryTool`) runs before every LLM request and injects top relevant memories directly into the system prompt; `load_memory` (`LoadMemoryTool`) exposes a standard function tool that the model calls only when historical context is needed.
- **Why you care:** Always preloading minimizes missed context on conversational preferences, whereas on-demand search avoids paying input-token overhead on turns that do not require past history.
- **Knob to turn:** Attach `preload_memory` when recall consistency dominates, `load_memory` when latency/token budget is tight, or both when an agent needs lightweight profile continuity plus targeted deep lookup.
- **Python intuition:**

```python
# illustrative
await memory_service.add_session_to_memory(completed_session_1)
matches = await memory_service.search_memory(
    app_name=engine_id, user_id=user_id, query="Outerwear Coats margin floor"
)
```

- **Worked example:** Comparing `preload_memory` vs. `load_memory` across a 10-turn merchandising review where only 2 turns reference last quarter's decisions:

| Tool Strategy | Extra Memory Calls / 10 Turns | Context Miss Risk | Best Fit |
| :--- | :---: | :---: | :--- |
| `preload_memory` only | 10 (every turn) | Lowest | User preferences, tone, standing constraints |
| `load_memory` only | ~2 (model-decided) | Moderate | Large institutional decision logs |
| Both (`l04_2`) | Preload concise profile + targeted query | Very Low | Executive analysts needing both continuity and precision |

- **Go deeper:** Review [Memory and State Primer](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb) for the distinction between short-term session state and long-term semantic memory.

## Architecture

```mermaid
sequenceDiagram
    participant Lead as Merchandising Lead
    participant Runner as ADK Runner
    participant Mem as VertexAiMemoryBankService
    Lead->>Runner: Session 1: "Outerwear margin floor is 42%, free shipping $75"
    Runner->>Mem: add_session_to_memory(completed_s1)
    Note over Lead,Mem: New week — brand-new empty Session 2
    Lead->>Runner: Session 2: "What are our Outerwear margin floor & shipping rules?"
    Runner->>Mem: preload_memory + load_memory(query)
    Mem-->>Runner: Relevant facts for (app_name, user_id)
    Runner-->>Lead: "42% margin floor and $75 free shipping threshold"
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m04_state_memory_and_knowledge/l04_1_agent_runtime_sessions/agent.py
+++ m04_state_memory_and_knowledge/l04_2_memory_bank/agent.py
@@ -1,43 +1,22 @@
-"""Lesson l04_1: Durable TheLook analyst session preferences backed by Agent Runtime Sessions."""
+"""Lesson l04_2: Cross-session TheLook institutional memory with preload_memory and load_memory."""
 
 from __future__ import annotations
 
 import os
-from typing import Any
 
 from google.adk.agents import LlmAgent
-from google.adk.tools.tool_context import ToolContext
+from google.adk.tools import load_memory, preload_memory
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
 
-
-def save_analyst_filter(key: str, value: str, tool_context: ToolContext) -> dict[str, str]:
-    """Persist a user-scoped TheLook reporting filter in session state."""
-    clean_key = key.strip().lower().replace(" ", "_")
-    clean_val = value.strip()
-    state_key = f"user:filter_{clean_key}"
-    tool_context.state[state_key] = clean_val
-    return {"saved_key": state_key, "value": clean_val, "status": "saved"}
-
-
-def get_analyst_filters(tool_context: ToolContext) -> dict[str, Any]:
-    """Read all persisted user-scoped TheLook reporting filters from session state."""
-    filters = {
-        k.removeprefix("user:filter_"): v
-        for k, v in tool_context.state.to_dict().items()
-        if isinstance(k, str) and k.startswith("user:filter_")
-    }
-    return {"filters": filters, "count": len(filters)}
-
-
 root_agent = LlmAgent(
-    name="thelook_session_analyst",
+    name="thelook_memory_analyst",
     model=MODEL_ID,
-    description="TheLook analyst storing and rehydrating durable user-scoped filters via Agent Runtime Sessions.",
+    description="TheLook merchandising analyst recalling cross-session margin decisions via Vertex AI Memory Bank.",
     instruction=(
-        "ROLE:THELOOK_SESSION_ANALYST Help analysts save and retrieve TheLook e-commerce reporting filters. "
-        "Call save_analyst_filter whenever the user specifies a region or category filter, and call "
-        "get_analyst_filters when asked to list saved preferences."
+        "ROLE:THELOOK_MEMORY_ANALYST Remember historical TheLook quarterly merchandising decisions across "
+        "separate sessions. Use preloaded memories automatically and call load_memory when an analyst asks "
+        "for specific past margin floors or shipping thresholds."
     ),
-    tools=[save_analyst_filter, get_analyst_filters],
+    tools=[preload_memory, load_memory],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`agent.py` stays ultra-compact (`<= 35` logical lines) by attaching both built-in ADK memory tools directly to `LlmAgent`:

```python
from google.adk.agents import LlmAgent
from google.adk.tools import load_memory, preload_memory

root_agent = LlmAgent(
    name="thelook_memory_analyst",
    model=MODEL_ID,
    tools=[preload_memory, load_memory],
)
```

`demo.py` executes two distinct sessions (`q4_planning_s1` and `q1_review_s2`), re-fetches Session 1 via `get_session()`, indexes it with `add_session_to_memory()`, and asserts recall in Session 2:

```python
from google.adk.memory import InMemoryMemoryService, VertexAiMemoryBankService
from google.adk.runners import Runner
```

When using Vertex AI Memory Bank user profiles (`retrieve_profiles()` / `VertexAiLoadProfilesTool`), structured profile facts persist alongside episodic memories under the same `(app_name, user_id)` boundary.

## Run It

### Deterministic Offline Mode (Zero Cloud Calls)

```bash
uv run --directory workshops/google-adk-advanced python m04_state_memory_and_knowledge/l04_2_memory_bank/demo.py --offline
```

### Live Google Cloud Mode (`us-central1` Memory Bank + `global` Gemini)

```bash
export GOOGLE_CLOUD_PROJECT="<your-project-id>"
export GOOGLE_CLOUD_LOCATION="global"
export GOOGLE_CLOUD_REGION="us-central1"
uv run --directory workshops/google-adk-advanced python m04_state_memory_and_knowledge/l04_2_memory_bank/demo.py
```

### Interactive ADK Web UI (Loopback Only)

```bash
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000
```

## Break-It

Stage 5 (`run_break_it`) indexes a sensitive merchandising margin rule under `user_id="analyst_alpha"` and then queries `search_memory()` as a brand-new tenant `user_id="analyst_beta_empty"`. It asserts `len(memories) == 0`, proving Memory Bank enforces strict user-level isolation across tenants.

## Cost and Cleanup

- **Offline cost:** `\$0.00` (uses `InMemoryMemoryService` and `ScriptedLlm`).
- **Live cost:** Nominal Gemini Flash tokens plus Memory Bank storage (`\$0.30/GiB-month` until purged).
- **Automatic cleanup:** Any ephemeral Agent Engine provisioned during live runs is recorded under `owner_tag="l04_2_memory_bank"` in `.adk_lab_state.json`. Stage 6 runs `adk_lab.teardown.teardown_owner("l04_2_memory_bank")`, which purges both `/sessions` and `/memories` before deleting the engine unless `--keep` is supplied.

## Exercise

Open `exercise.py` and implement:

1. `select_memory_tool_mode(latency_budget_ms, always_need_context)` — choose `"preload_memory"` vs. `"load_memory"` based on latency budget (`>= 200 ms`) and always-on context needs.
2. `format_memory_scope(app_name, user_id)` — validate non-empty whitespace-free isolation identifiers.

Run the reference solution:

```bash
uv run --directory workshops/google-adk-advanced python m04_state_memory_and_knowledge/l04_2_memory_bank/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Lesson l04_1 — Agent Runtime Sessions](../l04_1_agent_runtime_sessions/README.md).
- **Next:** [Lesson l04_3 — Vertex AI RAG Engine Grounding](../l04_3_rag_engine_grounding/README.md), moving from per-user memory to shared enterprise policy corpora.

## Official Documentation

- [ADK Sessions and Memory Guide](https://adk.dev/sessions/memory/)
- [Vertex AI Memory Bank ADK Quickstart](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/memory-bank/adk-quickstart)
- [Vertex AI Memory Bank Profiles](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/memory-bank/profiles)

## Go Deeper

- [Memory and State Primer](../../../../learning/16-agents-and-tool-use/03_memory_and_state.ipynb)
- [Scale on GCP: ADK and Agent Runtime](../../../../learning/16-agents-and-tool-use/07_scale_on_gcp_adk_and_agent_runtime.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
