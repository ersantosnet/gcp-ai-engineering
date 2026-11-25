# Lesson l04_3: Enterprise Policy Grounding with Vertex AI RAG Engine

> **Estimated time:** 30 min | **Level:** Advanced (L300) | **Measured cost:** \$0.00 (offline) / \$0.01–\$0.03 (live query against provisioned corpus) | **Google Cloud services:** Vertex AI, Vertex AI RAG Engine, Cloud Storage

## Why This Matters

Per-user Memory Bank stores personal and team conversation memories, but company-wide SOPs—return windows, margin floors, and BigQuery governance SLAs—must live in a versioned, auditable knowledge corpus shared across every analyst. `VertexAiRagRetrieval` connects an ADK `LlmAgent` directly to a managed Vertex AI RAG Engine corpus (`ragCorpora/*`) synced from Cloud Storage (`gs://<bucket>/rag_policies/`), grounding responses in verifiable policy passages with tunable recall (`similarity_top_k`) and precision (`vector_distance_threshold`).

## Learning Objectives

1. Configure `VertexAiRagRetrieval` declaratively in `agent.py` with `rag_resources`, `similarity_top_k`, and `vector_distance_threshold` without making import-time ADC calls.
2. Connect the synthetic TheLook policy corpus (`data/thelook_policies/*.md`, uploaded by `infra/main.tf` to `rag_policies/`) to grounded retrieval in both offline file-backed mode and live RAG Engine mode.
3. Diagnose precision-vs.-recall failure modes when `vector_distance_threshold` is set too tight (`0.01`).
4. Implement overlapping document chunking and regional corpus URI validation in `exercise.py`.

## 🧠 Intuition First

### Precision vs. Recall Knob: `vector_distance_threshold`

- **What it does:** Vertex AI RAG Engine embeds your query, retrieves the top `similarity_top_k` candidate chunks from the corpus, and drops any chunk whose vector distance exceeds `vector_distance_threshold`.
- **Why you care:** A loose threshold (e.g., `0.90`) pulls noisy unrelated paragraphs into the prompt, wasting tokens and diluting accuracy; an ultra-tight threshold (e.g., `0.01`) drops legitimate policy paragraphs and forces the agent to say "I don't know."
- **Knob to turn:** Start at `similarity_top_k=3`, `vector_distance_threshold=0.5`, then tune against a small labeled evaluation set (`l07_1`).
- **Python intuition:**

```python
# illustrative
thelook_rag_tool = VertexAiRagRetrieval(
    name="retrieve_thelook_policies",
    description="Retrieve grounded policy passages from the TheLook enterprise RAG corpus.",
    rag_resources=[{"rag_corpus": RAG_CORPUS}],
    similarity_top_k=3,
    vector_distance_threshold=0.5,
)
```

- **Worked example:** Our synthetic corpus contains three concise policy files (`thelook_return_policy.md`, `thelook_pricing_discount_policy.md`, `thelook_data_governance_sla.md`). Asking about the `\$500` refund approval rule retrieves the `TL-RET-2026` threshold section in the top 3 passages while filtering out unrelated discount rules:

| Query Topic | Policy Document Matched | Policy ID | Key Grounded Fact |
| :--- | :--- | :---: | :--- |
| Return window & refund cap | `thelook_return_policy.md` | `TL-RET-2026` | 30-day unworn window; `>= \$500` supervisor approval |
| Outerwear margin floor | `thelook_pricing_discount_policy.md` | `TL-PRC-2026` | 42% margin floor; max 25% markdown |
| BigQuery byte cap & DLP rule | `thelook_data_governance_sla.md` | `TL-GOV-2026` | `WriteMode.BLOCKED`, `<= 100 MB`, DLP before Model Armor |

- **Go deeper:** Explore chunking, hybrid retrieval, and RAG evaluation in [Retrieval-Augmented Generation Track](../../../../learning/13-retrieval-augmented-generation/README.md) and [Parsing and Chunking](../../../../learning/13-retrieval-augmented-generation/02_parsing_and_chunking.ipynb).

## Architecture

```mermaid
flowchart LR
    Docs["data/thelook_policies/*.md"] -->|"Terraform GCS Upload"| GCS["gs://&lt;bucket&gt;/rag_policies/"]
    GCS -->|"RAG Import"| Corpus["Vertex AI RAG Corpus<br/>(us-central1)"]
    Analyst["TheLook Analyst Query"] --> Agent["thelook_policy_rag_agent<br/>(LlmAgent)"]
    Agent -->|"VertexAiRagRetrieval<br/>top_k=3, threshold=0.5"| Corpus
    Corpus -->|"Top Grounded Passages"| Agent
```

## What Changed

<!-- adk-lesson-diff:start -->
```diff
--- m04_state_memory_and_knowledge/l04_2_memory_bank/agent.py
+++ m04_state_memory_and_knowledge/l04_3_rag_engine_grounding/agent.py
@@ -1,3 +1,3 @@
-"""Lesson l04_2: Cross-session TheLook institutional memory with preload_memory and load_memory."""
+"""Lesson l04_3: Enterprise policy grounding via Vertex AI RAG Engine (`VertexAiRagRetrieval`)."""
 
 from __future__ import annotations
@@ -6,17 +6,29 @@
 
 from google.adk.agents import LlmAgent
-from google.adk.tools import load_memory, preload_memory
+from google.adk.tools.retrieval.vertex_ai_rag_retrieval import VertexAiRagRetrieval
 
 MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
+RAG_REGION = (os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "").strip() or "us-central1"
+RAG_CORPUS = (
+    os.getenv("VERTEX_RAG_CORPUS", "").strip()
+    or f"projects/my-project-id/locations/{RAG_REGION}/ragCorpora/thelook-policies"
+)
+
+thelook_rag_tool = VertexAiRagRetrieval(
+    name="retrieve_thelook_policies",
+    description="Retrieve grounded policy passages from the TheLook enterprise RAG corpus.",
+    rag_resources=[{"rag_corpus": RAG_CORPUS}],
+    similarity_top_k=3,
+    vector_distance_threshold=0.5,
+)
 
 root_agent = LlmAgent(
-    name="thelook_memory_analyst",
+    name="thelook_policy_rag_agent",
     model=MODEL_ID,
-    description="TheLook merchandising analyst recalling cross-session margin decisions via Vertex AI Memory Bank.",
+    description="TheLook policy advisor grounding return, pricing, and governance answers in Vertex AI RAG Engine.",
     instruction=(
-        "ROLE:THELOOK_MEMORY_ANALYST Remember historical TheLook quarterly merchandising decisions across "
-        "separate sessions. Use preloaded memories automatically and call load_memory when an analyst asks "
-        "for specific past margin floors or shipping thresholds."
+        "ROLE:THELOOK_POLICY_RAG_AGENT Answer TheLook return, discount, and data governance questions "
+        "strictly using passages retrieved from the policy corpus. Cite policy IDs and exact thresholds."
     ),
-    tools=[preload_memory, load_memory],
+    tools=[thelook_rag_tool],
 )
```
<!-- adk-lesson-diff:end -->

## Code Walkthrough

`agent.py` constructs `VertexAiRagRetrieval` lazily (zero ADC calls at import time, making `adk web` and `AgentLoader` safe in CI):

```python
from google.adk.agents import LlmAgent
from google.adk.tools.retrieval.vertex_ai_rag_retrieval import VertexAiRagRetrieval

thelook_rag_tool = VertexAiRagRetrieval(
    name="retrieve_thelook_policies",
    description="Retrieve grounded policy passages from the TheLook enterprise RAG corpus.",
    rag_resources=[{"rag_corpus": RAG_CORPUS}],
    similarity_top_k=3,
    vector_distance_threshold=0.5,
)
```

Key design choices in `agent.py` and `demo.py`:

1. **Regional corpus binding:** `RAG_REGION` resolves from `GOOGLE_CLOUD_REGION` / `ADK_LAB_REGION` (`us-central1`), never `global`, because Vertex AI RAG Corpora are regional resources.
2. **Real file-backed offline retrieval:** In `demo.py`, `--offline` mode swaps `VertexAiRagRetrieval` for `search_local_thelook_policies()`, which reads the actual committed Markdown files under `workshops/google-adk-advanced/data/thelook_policies/` and ranks paragraphs by token overlap distance.
3. **Fail-closed live mode:** Live mode checks that `VERTEX_RAG_CORPUS` points to a real corpus (not `my-project-id`) and exits with code `2` and actionable setup instructions referencing `infra/README.md` if unconfigured.

## Run It

### Deterministic Offline Mode (Reads Real Local Policy Markdown Files)

```bash
uv run --directory workshops/google-adk-advanced python m04_state_memory_and_knowledge/l04_3_rag_engine_grounding/demo.py --offline
```

### Live Google Cloud Mode (Requires Provisioned Regional RAG Corpus)

```bash
export GOOGLE_CLOUD_PROJECT="<your-project-id>"
export GOOGLE_CLOUD_LOCATION="global"
export GOOGLE_CLOUD_REGION="us-central1"
export VERTEX_RAG_CORPUS="projects/<your-project-id>/locations/us-central1/ragCorpora/<corpus-id>"
uv run --directory workshops/google-adk-advanced python m04_state_memory_and_knowledge/l04_3_rag_engine_grounding/demo.py
```

### Interactive ADK Web UI (Loopback Only)

```bash
uv run --directory workshops/google-adk-advanced adk web --host 127.0.0.1 --port 8000
```

## Break-It

Stage 5 (`run_break_it`) runs retrieval with `vector_distance_threshold=0.01`, asserting that zero passages survive an overly aggressive cutoff and demonstrating why distance thresholds must be calibrated against real queries.

## Cost and Cleanup

- **Offline cost:** `\$0.00` (reads local `data/thelook_policies/*.md`).
- **Live cost:** Nominal embedding/indexing fees when importing the 3 small markdown files (~`4 KB` total) plus per-query Gemini Flash tokens (`< \$0.01`).
- **Cleanup:** Policy objects uploaded to GCS expire automatically after 7 days via the Terraform base bucket lifecycle policy; delete any manually created Vertex AI RAG Corpus when finished.

## Exercise

Open `exercise.py` and implement:

1. `chunk_policy_document(text, max_chars=400, overlap=60)` — validate window bounds and emit overlapping character chunks.
2. `validate_rag_corpus_name(corpus_uri)` — parse regional `projects/{project}/locations/{location}/ragCorpora/{corpus_id}` URIs and reject `"global"`.

Run the reference solution:

```bash
uv run --directory workshops/google-adk-advanced python m04_state_memory_and_knowledge/l04_3_rag_engine_grounding/solution.py --offline
```

## Builds On and Next

- **Builds on:** [Lesson l04_2 — Vertex AI Memory Bank](../l04_2_memory_bank/README.md).
- **Next:** [Lesson l04_4 — Conversational Analytics Data Agents](../l04_4_conversational_analytics_data_agents/README.md), querying structured BigQuery semantics through `DataAgentToolset`.

## Official Documentation

- [Vertex AI RAG Engine Overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/rag-engine/rag-overview)

## Go Deeper

- [Retrieval-Augmented Generation Track](../../../../learning/13-retrieval-augmented-generation/README.md)
- [Scale on GCP: RAG Engine and BigQuery](../../../../learning/13-retrieval-augmented-generation/07_scale_on_gcp_rag_engine_and_bigquery.ipynb)

## License

Licensed under the Apache License, Version 2.0 (`Apache-2.0`).
Copyright 2026 [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/).
