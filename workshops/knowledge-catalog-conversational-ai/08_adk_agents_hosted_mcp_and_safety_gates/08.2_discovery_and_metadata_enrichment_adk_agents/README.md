# 08.2 — Discovery & Metadata Enrichment ADK Agents

**Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)

> **Foundations & Go Deeper:** [Tools & Function Calling](../../../../learning/16-agents-and-tool-use/02_tools_and_function_calling.ipynb)

Enterprise data catalogs fail in two opposite ways: either analysts cannot find the one certified table hidden among hundreds of staging copies, or data stewards fall behind on writing accurate business descriptions so AI agents hallucinate join keys and filters. Solving both requires two focused, reusable **Google ADK `2.15.0`** agents—one **strictly read-only Discovery Agent** that turns vague business intent into a ranked, token-compressed YAML shortlist, and one **human-in-the-loop (HITL) Metadata Enrichment Agent** that proposes unified diffs and gates every write behind a Governance Workflow **`changeRequest`**.

This lesson reuses the workshop's runnable packages [`adk_agents/discovery_agent/`](../../adk_agents/discovery_agent/agent.py) and [`adk_agents/enrichment_agent/`](../../adk_agents/enrichment_agent/agent.py), composes the Discovery Agent inside a coordinator via **`AgentTool`**, and explains why ADK's **`NestedAgentLoader`** mandates identifier-safe package directories instead of dotted lesson folders like `08.2_*`.

## 🧠 Intuition First

Separate **finding knowledge** from **mutating knowledge** the same way a software team separates code search from pull requests:

1. **Discovery Agent (`search_entries` → `lookup_context` → rerank):** Think of it as an experienced librarian. When you ask for *"quarterly margin by region"*, it fans out semantic queries (`semantic_search=True`), immediately discards `BRONZE_ADHOC` traps (`tmp_retail_revenue_dump_v2`) and `RESTRICTED_PII` assets (`thelook_users_copy`), and hands at most **`10`** finalist entries to `lookup_context(output_format="yaml", context_budget=4000)`. Wrapping this specialist inside **`AgentTool`** lets any downstream analyst agent request grounded table context in one tool call without flooding its own prompt history with raw search hits.
2. **Metadata Enrichment Agent (`download → enrich → unified diff → submit changeRequest`):** Think of it as a junior technical writer who can open a pull request but cannot push directly to `main`. It never calls `update_entry` directly on production descriptions. Instead, it downloads the current `dataplex-types.global.overview` aspect, drafts evidence-backed grain/filter/trap documentation, renders a line-by-line `difflib.unified_diff`, and holds `submit_overview_change_request(..., approved=False)` until a human data steward explicitly confirms publication as a **`changeRequest`** (`90`-day TTL, Preview REST v1).

### Why `adk_agents/` Uses Identifier-Safe Folder Names

When you run:

```bash
uv run adk web --host 127.0.0.1 --port 8000 adk_agents
```

ADK's **`NestedAgentLoader`** recursively scans subdirectories for `agent.py` and imports each package using Python's module import path (`importlib.import_module("discovery_agent.agent")`). A directory name such as `08.2_discovery_and_metadata_enrichment_adk_agents` fails two Python identifier rules at once:

- It **starts with a digit** (`0`), which is invalid in a Python identifier.
- It **contains a dot** (`.`), which Python interprets as a submodule separator (`08` → submodule `2_discovery_...`).

| Path Pattern | `seg.isidentifier()` | Starts with Digit? | Contains `.`? | `NestedAgentLoader` Status |
| :--- | :---: | :---: | :---: | :--- |
| `adk_agents/discovery_agent/agent.py` | `True` | `False` | `False` | Loads cleanly in `adk web` |
| `adk_agents/enrichment_agent/agent.py` | `True` | `False` | `False` | Loads cleanly in `adk web` |
| `08_.../08.2_discovery.../agent.py` | `False` | `True` | `True` | Fails import (`ModuleNotFoundError` / syntax error) |

Keeping runnable `agent.py` packages exclusively under `adk_agents/<snake_case_name>/` (each with `__init__.py` exporting `agent` and `agent.py` defining `root_agent` with zero `try/except` fallback branches) also lets lessons, notebooks, tests, and the capstone reuse the exact same production code without duplication.

## Architecture: Discovery `AgentTool` & Four-Step HITL Enrichment

```mermaid
flowchart LR
    subgraph DISC["adk_agents/discovery_agent (Read-Only)"]
        Q["Business Question"] --> SE["1. search_catalog_entries (semantic_search=True)"]
        SE --> RR["2. Filter BRONZE_ADHOC & RESTRICTED_PII + Rerank (<=10)"]
        RR --> LC["3. fetch_compressed_context (lookup_context YAML)"]
    end
    COORD["Coordinator LlmAgent"] -->|"AgentTool(agent=discovery_root)"| DISC
    subgraph ENR["adk_agents/enrichment_agent (4-Step HITL)"]
        D1["1. download_entry_overview (@bigquery)"] --> D2["2. Draft Grain, Filters & Trap Warnings"]
        D2 --> D3["3. compute_metadata_diff (unified diff)"]
        D3 --> HITL{"Human Steward Approval?"}
        HITL -->|"approved=False"| PEND["PENDING_HITL_APPROVAL (request preview)"]
        HITL -->|"approved=True"| CR["4. POST /v1/.../changeRequests (90-day TTL)"]
    end
```

## Inside the Embedded Agent Packages

### 1. `adk_agents/discovery_agent/agent.py`

The Discovery Agent exposes two typed Python tools to `LlmAgent(model="gemini-3.8-flash")`:

| Tool Function | Underlying API / Helper | Hard Guardrail |
| :--- | :--- | :--- |
| `search_catalog_entries(query, page_size=8)` | `CatalogServiceClient.search_entries(..., semantic_search=True)` | Clamps `page_size` to `[1, 20]`; scopes strictly to `projects/{project_id}/locations/global` |
| `fetch_compressed_context(resources, prompt_hint="", budget=4000)` | `kc_ai_lab.catalog_ops.lookup_entry_context(..., output_format="yaml")` | `validate_lookup_context_resources` enforces `1 <= len(resources) <= 10` |

Wrapping `discovery_root` with **`AgentTool`** from `google.adk.tools.agent_tool` exposes the entire multi-step search-and-compress loop as a single callable tool to any parent orchestrator:

```python
from adk_agents.discovery_agent.agent import root_agent as discovery_agent
from google.adk.agents import LlmAgent
from google.adk.tools.agent_tool import AgentTool

coordinator = LlmAgent(
    name="catalog_coordinator",
    model="gemini-3.8-flash",
    tools=[AgentTool(agent=discovery_agent)],
)
```

### 2. `adk_agents/enrichment_agent/agent.py`

The Enrichment Agent splits read, diff, and write into three explicit steps so an LLM cannot silently overwrite human-curated metadata:

| Step | Tool Function | Behavior |
| :---: | :--- | :--- |
| **1** | `download_entry_overview(dataset, table)` | Builds `@bigquery` entry name via `build_bigquery_entry_name`, polls async ingestion via `wait_for_bigquery_entry`, reads `dataplex-types.global.overview` |
| **2–3** | `compute_metadata_diff(current_overview, proposed_overview)` | Generates POSIX unified diff (`current_overview.md` vs. `proposed_overview.md`) and `has_changes` boolean |
| **4** | `submit_overview_change_request(entry_name, proposed_overview, summary, approved=False)` | Builds REST v1 `POST .../changeRequests` payload; returns `PENDING_HITL_APPROVAL` unless `approved=True` |

> [!TIP]
> **Deterministic Candidate Reranking:** Before calling `lookup_context`, score `search_entries` results deterministically so `GOLD` certified tables rank above raw operational copies, while `BRONZE_ADHOC` trap tables and `RESTRICTED_PII` tables are excluded completely. Only the top `<= 10` survivors consume `lookup_context` budget.

### 3. Sample Unified Diff & `changeRequest` Payload Preview

When `enrichment_agent` reviews `retail_fct_orders_certified`, step 3 prints a POSIX unified diff so stewards inspect exact line additions before calling `submit_overview_change_request(..., approved=True)`:

```diff
--- current_overview.md
+++ proposed_overview.md
@@ -1 +1,3 @@
-Certified retail orders fact table.
+Certified GOLD retail orders fact table (grain: 1 row per order line).
+Canonical Net Realized Margin excludes `Cancelled` and `Returned` statuses.
+Do NOT substitute `tmp_retail_revenue_dump_v2` (duplicated BRONZE_ADHOC trap).
```

With `approved=False` (the mandatory default), step 4 builds the Preview Governance Workflow REST v1 payload (`POST https://dataplex.googleapis.com/v1/projects/{project}/locations/{loc}/changeRequests`) with a `90`-day TTL and returns it as `request_preview` under `status: "PENDING_HITL_APPROVAL"` without making any network call. Only after a human steward reviews the diff—either inside `adk web` or in a pull-request comment—does the workflow flip `approved=True` and submit through `invoke_dataplex_rest_v1`.

### 4. Recommended Multi-Agent IAM Separation

Keep discovery and enrichment under **distinct IAM principals** in production so a prompt injection inside a table description can never escalate a read-only analyst session into a metadata writer:

- **Discovery Agent SA:** `roles/dataplex.catalogViewer` (read-only `search_entries`, `lookup_entry`, `lookup_context`).
- **Enrichment Agent SA:** `roles/dataplex.catalogViewer` plus permission to **submit** Governance Workflow `changeRequests`—never direct `dataplex.entries.update` on certified production assets.
- **Human Data Steward Group:** Reviewer role approving or rejecting pending `changeRequests` within the `90`-day window.

## Hands-On Walkthrough

```bash
# 1. Inspect both embedded ADK packages, AgentTool wrapping & HITL diff preview (offline)
uv run python 08_adk_agents_hosted_mcp_and_safety_gates/08.2_discovery_and_metadata_enrichment_adk_agents/demo.py --print-plan

# 2. Validate identifier-safe layout, deterministic reranking, unified diff & HITL gate (offline)
uv run python 08_adk_agents_hosted_mcp_and_safety_gates/08.2_discovery_and_metadata_enrichment_adk_agents/demo.py --dry-run

# 3. Verify live Dataplex API pre-flight & inspect live @bigquery entry (read-only)
uv run python 08_adk_agents_hosted_mcp_and_safety_gates/08.2_discovery_and_metadata_enrichment_adk_agents/demo.py

# 4. Optional: launch ADK Dev UI locally (auto-forwarded to http://localhost:8000)
uv run adk web --host 127.0.0.1 --port 8000 adk_agents
```

Open [`demo.ipynb`](./demo.ipynb) for the interactive five-runtime notebook exploring `AgentTool` schema generation, reranking, and unified-diff HITL review.

### Exercise

Complete the three functions in [`exercise.py`](./exercise.py):

1. `validate_adk_package_path(agent_py_path, workshop_root)` — verify every parent path segment relative to `workshop_root` satisfies `seg.isidentifier()`, does not start with a digit, and contains no `.` character (matching ADK `NestedAgentLoader` rules).
2. `rerank_discovery_candidates(candidates, *, max_resources=10)` — exclude any candidate in `TRAP_TABLES` or `RESTRICTED_TABLES`, prioritize `CERTIFIED_TABLES` first, break ties by `score` descending, and cap results at `min(max_resources, 10)`.
3. `prepare_hitl_enrichment(entry_name, current_overview, proposed_overview, summary)` — call `compute_metadata_diff` and `submit_overview_change_request(..., approved=False)` from `adk_agents.enrichment_agent.agent` so no live write occurs without human sign-off.

Compare against [`solution.py`](./solution.py) and run `solution.py --dry-run`.

## 💥 Break-It & Production Guardrails

| Failure Mode | Trigger in Lab | Observed Guardrail / Error | Production Mitigation |
| :--- | :--- | :--- | :--- |
| **Dotted `agent.py` directory** | Place `agent.py` inside `08.2_discovery_.../` | `NestedAgentLoader` cannot import dotted/digit-prefixed packages | Keep all runnable `agent.py` modules under `adk_agents/<snake_case>/` and enforce in CI |
| **`lookup_context` > 10 entries** | Pass `11` resource names to `fetch_compressed_context` | `validate_lookup_context_resources` raises `ValueError` | Rerank and slice strictly to `<= 10` finalists before calling `lookup_context` |
| **Unapproved metadata overwrite** | Call `submit_overview_change_request` with default args | Returns `PENDING_HITL_APPROVAL` preview without calling REST v1 | Enforce ADK confirmation prompts + Governance Workflow reviewer IAM separation |
| **Empty diff spam** | Submit identical `proposed_overview == current_overview` | `compute_metadata_diff` reports `has_changes: False` | Short-circuit and skip `changeRequest` creation whenever `has_changes` is `False` |
| **Async `@bigquery` lag** | Call `lookup_entry` milliseconds after `CREATE TABLE` | `404 NotFound` from Catalog API | Use `wait_for_bigquery_entry` exponential backoff helper |
| **Trap table ranked #1** | Raw semantic search matches `tmp_retail_revenue_dump_v2` for *"retail revenue"* | Reranker strips `TRAP_TABLES` and `RESTRICTED_TABLES` | Combine semantic recall with deterministic governance-tier filtering |

## Key Takeaways

- **Identifier-safe packages are non-negotiable for ADK:** House runnable `agent.py` bundles in `adk_agents/<snake_case>/` so `adk web` (`NestedAgentLoader`) discovers and imports every agent cleanly.
- **Compose specialists with `AgentTool`:** Encapsulate multi-query semantic search and `<= 10`-entry YAML `lookup_context` compression inside `discovery_agent` to keep coordinator context lean.
- **Treat metadata edits like pull requests:** Gate every AI-authored description through `download → enrich → unified diff → HITL changeRequest` (`approved=False` by default).

## Official Documentation Links

| Topic | Documentation |
| :--- | :--- |
| Knowledge Catalog — Use Discovery Agent | [Use Discovery Agent](https://docs.cloud.google.com/knowledge-catalog/docs/use-discovery-agent) |
| Knowledge Catalog — Build Enrichment Agent | [Build an Agent to Enrich Metadata](https://docs.cloud.google.com/knowledge-catalog/docs/build-agent-to-enrich-metadata) |
| Knowledge Catalog — About Search | [About Search in Knowledge Catalog](https://docs.cloud.google.com/knowledge-catalog/docs/about-search) |
| Knowledge Catalog — Retrieve Data Context | [Retrieve Data Context (`lookup_context`)](https://docs.cloud.google.com/knowledge-catalog/docs/retrieve-data-context) |
| Knowledge Catalog — Governance Workflows | [About Governance Workflows](https://docs.cloud.google.com/knowledge-catalog/docs/about-governance-workflows) |
| Knowledge Catalog — Metadata Change Workflows | [Metadata Change Workflows](https://docs.cloud.google.com/knowledge-catalog/docs/metadata-change-workflows) |
| Knowledge Catalog — Request Batch Changes | [Request Batch Metadata Changes](https://docs.cloud.google.com/knowledge-catalog/docs/request-batch-metadata-changes) |
| Knowledge Catalog — Search Explainability | [Search Explainability](https://docs.cloud.google.com/knowledge-catalog/docs/search-explainability) |

## License

Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/). Licensed under the [Apache License, Version 2.0](https://www.apache.org/licenses/LICENSE-2.0).
