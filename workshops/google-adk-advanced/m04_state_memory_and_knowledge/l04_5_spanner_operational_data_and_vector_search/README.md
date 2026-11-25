# Lesson l04_5: Operational Data & Vector Search with Cloud Spanner (Optional D10)

> **Estimated time:** 35 min | **Level:** Advanced (L300) | **Measured cost:** \$0.00 (offline / Spanner `FREE_INSTANCE` trial) | **Google Cloud services:** Cloud Spanner (optional opt-in), Vertex AI (`gemini-embedding-2`)

> [!NOTE]
> **Optional Lab (Excluded from `tests/live_smoke.txt`):** Cloud Spanner provisioning (`enable_spanner`) defaults to `false` in `infra/variables.tf` and this lesson is intentionally excluded from automated `--live-gcp` smoke runs so learners never incur unexpected database compute charges.

## Why This Matters

BigQuery excels at analytical aggregations across millions of historical TheLook rows, whereas real-time order fulfillment requires strongly consistent operational reads alongside low-latency product similarity search. ADK `2.15.0`'s `SpannerToolset` lets a single read-only agent combine exact operational SQL (`spanner_execute_sql`) and native cosine vector search (`spanner_vector_store_similarity_search`) backed by `gemini-embedding-2` without moving data out of Cloud Spanner.

## Learning Objectives

1. Configure `SpannerToolset` with `SpannerToolSettings(capabilities=[Capabilities.DATA_READ], query_result_mode=QueryResultMode.DICT_LIST)` so the agent can never mutate operational tables.
2. Attach `SpannerVectorStoreSettings` targeting `gemini-embedding-2`, `vector_length=768`, `distance_type="COSINE"`, and `nearest_neighbors_algorithm="EXACT_NEAREST_NEIGHBORS"`.
3. Exercise exact cosine similarity ranking offline via `adk_lab.fakes.FakeSpannerClient` with zero cloud resources.
4. Catch invalid vector dimension configurations (`vector_length=0`) early via Pydantic `ValidationError` in Stage 5 Break-It.

## 🧠 Intuition First

### Operational SQL + Cosine Vector Search in One Store

- **What it does:** `SpannerToolSettings` gates which capabilities ADK exposes (`Capabilities.DATA_READ` only), while `SpannerVectorStoreSettings` tells ADK which embedding column, Vertex AI embedding model (`gemini-embedding-2`), and distance metric (`COSINE`) to run for nearest-neighbor search.
- **Why you care:** Joining live order status (`ORD-9002`, `SHIPPED`) with semantic product recommendations inside one transactional database eliminates stale sync pipelines between your OLTP store and an external vector index.
- **Knob to turn:** Start with `EXACT_NEAREST_NEIGHBORS` for small-to-medium catalogs (`< 100k` SKUs) for 100% recall, and switch to ScaNN approximate search (`APPROXIMATE_NEAREST_NEIGHBORS`) with a vector index when catalogs scale into the millions.
- **Python intuition:**

```python
# illustrative
sim = sum(a * b for a, b in zip(q, v)) / (math.dist(q, [0] * len(q)) * math.dist(v, [0] * len(v)))
```

- **Worked example:** Against our seeded TheLook catalog (`Insulated Winter Parka`, `Merino Wool Scarf`, `Slim Indigo Denim Jeans`, `Canvas Travel Backpack`), a winter outerwear query vector `[0.94, 0.28, 0.14]` ranks `Insulated Winter Parka` first (`~0.999` cosine similarity) and `Merino Wool Scarf` second (`~0.958`), while `Canvas Travel Backpack` drops to the bottom (`~0.295`).
- **Go deeper:** Explore vector geometry, ANN indexes, and embedding tuning in [Embeddings and Vector Search Track](../../../../learning/08-embeddings/README.md) and [Semantic Search from Scratch](../../../../learning/08-embeddings/04_semantic_search_from_scratch.ipynb).

## Architecture

```mermaid
flowchart LR
    Query["Order Status + Product Recommendation"] --> Agent["thelook_spanner_ops_agent<br/>(LlmAgent)"]
    Agent -->|"SpannerToolset<br/>Capabilities.DATA_READ"| SQL["spanner_execute_sql<br/>Live Order Status"]
    Agent -->|"SpannerVectorStoreSettings<br/>gemini-embedding-2 + COSINE"| Vec["spanner_vector_store_similarity_search<br/>Product Embeddings"]
    SQL --> DB["Cloud Spanner<br/>thelook_orders (FREE_INSTANCE opt-in)"]
    Vec --> DB
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m04_state_memory_and_knowledge/l04_4_conversational_analytics_data_agents/agent.py
+++ m04_state_memory_and_knowledge/l04_5_spanner_operational_data_and_vector_search/agent.py
@@ -1,3 +1,3 @@
-"""Lesson l04_4: Read-only Conversational Analytics over TheLook via ADK `DataAgentToolset`."""
+"""Lesson l04_5 (Optional D10): Read-only Cloud Spanner SQL and gemini-embedding-2 vector search."""
 
 from __future__ import annotations
@@ -6,30 +6,50 @@
 
 from google.adk.agents import LlmAgent
-from google.adk.tools.data_agent import DataAgentToolset
-from google.adk.tools.data_agent.config import DataAgentToolConfig
+from google.adk.tools.spanner import SpannerToolset
+from google.adk.tools.spanner.settings import (
+    Capabilities,
+    QueryResultMode,
+    SpannerToolSettings,
+    SpannerVectorStoreSettings,
+)
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
-DATA_AGENT_REGION = (os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "").strip() or "us-central1"
+EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "").strip() or "gemini-embedding-2"
+PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT", "").strip() or "my-project-id"
+SPANNER_INSTANCE = os.getenv("SPANNER_INSTANCE_ID", "").strip() or "adk-thelook-ops"
+SPANNER_DATABASE = os.getenv("SPANNER_DATABASE_ID", "").strip() or "thelook_orders"
 
-readonly_data_agent_config = DataAgentToolConfig(
-    max_query_result_rows=50,
-    enable_data_agent_modification=False,
-    location=DATA_AGENT_REGION,
+spanner_vector_settings = SpannerVectorStoreSettings(
+    project_id=PROJECT_ID,
+    instance_id=SPANNER_INSTANCE,
+    database_id=SPANNER_DATABASE,
+    table_name="thelook_product_vectors",
+    content_column="title",
+    embedding_column="embedding",
+    vector_length=768,
+    vertex_ai_embedding_model_name=EMBEDDING_MODEL,
+    selected_columns=["product_id", "title"],
+    nearest_neighbors_algorithm="EXACT_NEAREST_NEIGHBORS",
+    distance_type="COSINE",
+    top_k=3,
 )
 
-thelook_data_agent_toolset = DataAgentToolset(
-    data_agent_tool_config=readonly_data_agent_config,
+spanner_settings = SpannerToolSettings(
+    capabilities=[Capabilities.DATA_READ],
+    max_executed_query_result_rows=50,
+    query_result_mode=QueryResultMode.DICT_LIST,
+    vector_store_settings=spanner_vector_settings,
 )
 
+thelook_spanner_toolset = SpannerToolset(spanner_tool_settings=spanner_settings)
+
 root_agent = LlmAgent(
-    name="thelook_conversational_analyst",
+    name="thelook_spanner_ops_agent",
     model=MODEL_ID,
-    description="TheLook read-only Conversational Analytics agent backed by BigQuery Data Agents.",
+    description="TheLook operational order and product vector-search agent over read-only Cloud Spanner.",
     instruction=(
-        "ROLE:THELOOK_DATA_AGENT_ANALYST Answer business questions about TheLook revenue, categories, "
-        "and orders using your read-only DataAgentToolset tools (list_accessible_data_agents, "
-        "get_data_agent_info, ask_data_agent). Always target the configured GOOGLE_CLOUD_PROJECT as "
-        "billing projectId rather than bigquery-public-data."
+        "ROLE:THELOOK_SPANNER_OPS_AGENT Look up operational order statuses with read-only Spanner SQL "
+        "and recommend semantically similar TheLook products via cosine vector similarity search."
     ),
-    tools=[thelook_data_agent_toolset],
+    tools=[thelook_spanner_toolset],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`agent.py` uses ADK `2.15.0`'s verified `SpannerToolSettings` and `SpannerVectorStoreSettings` from `google.adk.tools.spanner.settings` (zero import-time ADC calls):

```python
from google.adk.tools.spanner import SpannerToolset
from google.adk.tools.spanner.settings import (
    Capabilities,
    QueryResultMode,
    SpannerToolSettings,
    SpannerVectorStoreSettings,
)

spanner_settings = SpannerToolSettings(
    capabilities=[Capabilities.DATA_READ],
    max_executed_query_result_rows=50,
    query_result_mode=QueryResultMode.DICT_LIST,
    vector_store_settings=spanner_vector_settings,
)
thelook_spanner_toolset = SpannerToolset(spanner_tool_settings=spanner_settings)
```

In `demo.py`, `--offline` mode backs both `spanner_execute_sql` and `spanner_vector_store_similarity_search` with `adk_lab.fakes.FakeSpannerClient`, performing genuine cosine similarity math over seeded TheLook embeddings.

| Setting Field | Configured Value | Why It Matters |
| :--- | :--- | :--- |
| `capabilities` | `[Capabilities.DATA_READ]` | Blocks any DDL/DML writes from agent SQL |
| `query_result_mode` | `QueryResultMode.DICT_LIST` | Returns named column dictionaries for clear LLM grounding |
| `vector_length` | `768` | Must match the `gemini-embedding-2` output dimension stored in Spanner |
| `distance_type` | `"COSINE"` | Scale-invariant angular similarity for semantic text embeddings |
| `nearest_neighbors_algorithm` | `"EXACT_NEAREST_NEIGHBORS"` | Exact recall for small/medium catalogs; switch to ANN with ScaNN index at scale |
| `enable_spanner` (Terraform) | `false` (default) | Prevents unintended database spend; keeps `l04_5` off `tests/live_smoke.txt` |

## Run It

### Deterministic Offline Mode (Recommended Default — Zero Cloud Cost)

```bash
uv run --directory workshops/google-adk-advanced python m04_state_memory_and_knowledge/l04_5_spanner_operational_data_and_vector_search/demo.py --offline
```

### Optional Live Mode (Only After Enabling `enable_spanner = true` in `infra/terraform.tfvars`)

```bash
export GOOGLE_CLOUD_PROJECT="<your-project-id>"
export GOOGLE_CLOUD_LOCATION="global"
export GOOGLE_CLOUD_REGION="us-central1"
export SPANNER_INSTANCE_ID="adk-thelook-ops"
export SPANNER_DATABASE_ID="thelook_orders"
uv run --directory workshops/google-adk-advanced python m04_state_memory_and_knowledge/l04_5_spanner_operational_data_and_vector_search/demo.py
```

### Interactive ADK Web UI (Loopback Only)

```bash
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000
```

## Break-It

Stage 5 (`run_break_it`) validates two safety boundaries:

1. Asserts `spanner_settings.capabilities == [Capabilities.DATA_READ]` so write operations are excluded.
2. Passes `vector_length=0` into `SpannerVectorStoreSettings(...)`, proving Pydantic raises `ValidationError` before any Spanner query executes.

## Cost and Cleanup

- **Offline cost:** `\$0.00` (runs `FakeSpannerClient` + `ScriptedLlm`).
- **Live cost:** `\$0.00` on an eligible 90-day Spanner `FREE_INSTANCE` trial (`spanner_use_free_trial = true` in `infra/variables.tf`), or provisioned processing unit rates if overridden. `gemini-embedding-2` costs `\$0.15/1M` input tokens.
- **Cleanup:** Keep `enable_spanner = false` unless explicitly testing this lab; if enabled, destroy the trial instance via `terraform -chdir=workshops/google-adk-advanced/infra destroy` or `adk_lab.teardown`.

## Exercise

Open `exercise.py` and implement `build_spanner_vector_settings(project_id, instance_id, database_id, vector_length=768)` pinned to `gemini-embedding-2` and `COSINE` distance.

Verify with the reference solution:

```bash
uv run --directory workshops/google-adk-advanced python m04_state_memory_and_knowledge/l04_5_spanner_operational_data_and_vector_search/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Lesson l04_4 — Conversational Analytics Data Agents](../l04_4_conversational_analytics_data_agents/README.md).
- **Next:** [Module 05 — Governance, Zero-Trust Identity, Gateway, and Model Armor](../../m05_governance_and_security/README.md).

## Official Documentation

- [ADK Cloud Spanner Integration](https://adk.dev/integrations/spanner/)
- [Vertex AI Gemini Embedding 2 Model](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/gemini/embedding-2)

## Go Deeper

- [Embeddings and Vector Search Track](../../../../learning/08-embeddings/README.md)
- [Scale on GCP: Embeddings and Vector Search](../../../../learning/08-embeddings/08_scale_on_gcp_embeddings_and_vector_search.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
