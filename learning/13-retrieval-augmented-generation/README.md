# 13 · Retrieval-Augmented Generation

> **Core question:** *How do we ground foundation models in private, fast-changing enterprise knowledge — and prove that every generated token is faithful, cited, and free of hallucination?*

**Status:** ✅ Active Curriculum · 7 notebooks (three ⚡ express, one ☁️) · last verified 2026-10-19 · [roadmap §6](../roadmap.md#suggested-folder-13-retrieval-augmented-generation-priority-a)

> [!WARNING]
> **NotebookLM Grounding Unavailable (partial):** new NotebookLM queries could not be run while this folder
> was built (the NotebookLM CLI could not authenticate). Tier 1 facts below come from answers fetched during
> planning; everything else falls back to Tier 2 (official documentation and papers, linked inline) and
> Tier 3 (pre-training memory, checked by executable assertions in the notebooks). Run `notebooklm login`
> to restore Tier 1 grounding.

## The idea in 60 seconds

Foundation models possess immense reasoning capabilities and broad parametric memory, but their training cutoff dates prevent them from knowing today's data, and they cannot access private enterprise files or databases. Naively retraining or fine-tuning models on new data is slow, expensive, and risks catastrophic forgetting.

**Retrieval-Augmented Generation (RAG)** solves this by decoupling *reasoning* from *knowledge storage*. Instead of storing facts in neural weights, RAG treats an external knowledge base as a dynamic memory bank:
1. **Ingest & Parse:** Raw documents (Markdown, PDFs, spreadsheets) are decomposed into layout-aware, semantically cohesive chunks.
2. **Index:** Chunks are indexed across dense vector spaces ($O(1)$ semantic similarity) and sparse lexical inverted indices (BM25 for exact tokens, error codes, and flags).
3. **Retrieve:** When a user queries the system, hybrid retrieval (dense + sparse fused via Reciprocal Rank Fusion) and cross-encoder rerankers surface the most authoritative passages.
4. **Structured & Graph Expansion:** For relational and quantitative queries, GraphRAG traverses typed dependency edges ($A \to B \to C$) using Personalized PageRank, while Text-to-SQL safely executes analytical aggregations.
5. **Agentic Reflection:** A corrective state machine grades evidence quality, rewrites unhelpful queries, executes fallbacks, and verifies that every output claim is strictly grounded in cited passages, cleanly abstaining when evidence is absent.
6. **Cloud Scale:** In enterprise production, RAG pipelines scale across Vertex AI Agent Platform RAG Engine (with Document AI layout parsing) and BigQuery SQL RAG (`VECTOR_SEARCH` + `AI.GENERATE` under `maximum_bytes_billed` cost caps).

## Concept map

```mermaid
flowchart LR
    A["01 ⚡ Naive RAG from Scratch<br/>(Dense Retrieval, Assembly, Citations, Failure Taxonomy)"] --> B["02 Parsing and Chunking<br/>(Recursive, Semantic, Tables, Chunk Sweep)"]
    B --> C["03 ⚡ Advanced Retrieval<br/>(Hybrid RRF, Rerankers, HyDE, Multi-Query, Parent-Child)"]
    C --> D["04 ⚡ RAG Evaluation<br/>(RAG Triad, Faithfulness, Relevance, Golden Set)"]
    D --> E["05 GraphRAG & Structured Retrieval<br/>(Property Graph, Personalized PageRank, Text-to-SQL)"]
    E --> F["06 Agentic RAG & Corrective Loops<br/>(CRAG / Self-RAG, Chunk Grading, Deduplication, Abstention)"]
    F --> G["07 ☁️ Scale on GCP RAG Engine & BigQuery<br/>(Vertex RAG Corpus, Document AI Parser, BQ VECTOR_SEARCH)"]
    E --> H["🎯 Mini-Project: Enterprise Hybrid RAG Router<br/>(Multi-Engine Dispatch, Corrective State Machine, SLA Benchmarks)"]
    F --> H
```

## Why an AI engineer cares

1. **Hallucination elimination and verifiable audit trails:**
   - In production finance, medicine, and cloud infrastructure, an AI system cannot answer from "intuition." RAG enforces strict provenance: every assertion must cite a verifiable chunk ID `[doc:XYZ]`, allowing auditors to trace generated claims back to primary source documents.
2. **Overcoming the vector multi-hop blind spot:**
   - Flat vector search retrieves passages based on lexical or semantic similarity to the query. For multi-hop dependency questions (e.g. *"Which services are impacted if auth-token-service fails?"*), flat vector search misses 2-hop dependents whose documentation lacks the query's keywords. GraphRAG with Personalized PageRank restores 100% relational recall.
3. **Zero-ETL analytics via Text-to-SQL retrieval:**
   - Text chunks cannot compute averages, sums, or percentiles. Merging unstructured semantic search with safe, schema-grounded Text-to-SQL allows agents to answer both qualitative concepts and quantitative metrics in a single conversation.
4. **Agentic self-correction avoids cascading failures:**
   - Single-shot Naive RAG fails whenever initial retrieval is noisy. Agentic Corrective RAG (CRAG) implements closed-loop reflection: grading chunk quality, rewriting ambiguous search queries, pivoting across tools, and enforcing strict step budgets to prevent runaway execution costs.
5. **Cost containment in the cloud:**
   - Cloud vector searches without query bounds can trigger massive full-table warehouse scans. BigQuery SQL RAG pairs vector indices with hard `maximum_bytes_billed` caps, ensuring production queries fail safely before incurring unplanned expenses.

## Notebooks

| # | Notebook | What you build | ⏱️ Time | FAST_MODE CPU run | Prerequisites |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 ⚡ | [`01_naive_rag_from_scratch.ipynb`](01_naive_rag_from_scratch.ipynb) | End-to-end naive RAG pipeline from scratch with citation generation and failure taxonomy | 45 min | 1.0 min | Folder 08 |
| 2 | [`02_parsing_and_chunking.ipynb`](02_parsing_and_chunking.ipynb) | Fixed, recursive, and structure-aware chunking with table preservation and chunk-size sweep | 60 min | 1.5 min | 13/01 |
| 3 ⚡ | [`03_advanced_retrieval.ipynb`](03_advanced_retrieval.ipynb) | Hybrid dense + BM25 with Reciprocal Rank Fusion (RRF), Cross-Encoder reranking, and HyDE | 60 min | 2.0 min | 13/01, 13/02 |
| 4 ⚡ | `04_rag_evaluation.ipynb` | RAG Triad evaluation (faithfulness, answer relevance, context recall) with automated LLM judges | 60 min | 1.8 min | 13/03 |
| 5 | [`05_graphrag_and_structured_retrieval.ipynb`](05_graphrag_and_structured_retrieval.ipynb) | Microservice property graph in NetworkX, 2-hop expansion, Personalized PageRank, and Text-to-SQL | 60 min | 1.5 min | 13/03 |
| 6 | [`06_agentic_rag.ipynb`](06_agentic_rag.ipynb) | Corrective RAG state machine with 4 tools, query grading, deduplication, and safe abstention | 60 min | 1.5 min | 13/05 |
| 7 ☁️ | [`07_scale_on_gcp_rag_engine_and_bigquery.ipynb`](07_scale_on_gcp_rag_engine_and_bigquery.ipynb) | Vertex AI RAG Engine, Document AI Layout Parser, BigQuery `VECTOR_SEARCH` + `AI.GENERATE` | 45 min | Draft (Phase 6) | 13/03, 13/05 |

⚡ = express path (three notebooks covering the foundational concepts in ~40% of the time). ☁️ = Google Cloud scale-out notebook (requires a billing-enabled GCP project).

**🎯 Mini-project:** See [`challenges/README.md`](challenges/README.md) for the **Enterprise Hybrid RAG & Corrective Router**.

## How to run

```bash
cd learning
uv sync --group embeddings --group gcp        # or: uv sync --all-groups
uv run --group dev jupyter lab --ip 127.0.0.1 --port 8888 --no-browser   # open http://localhost:8888
```

`FAST_MODE=1` (default) keeps every notebook execution under 3 minutes on CPU; `FAST_MODE=0` runs full corpus sweeps and extended evaluations.

## Glossary

| Term | Meaning |
| :--- | :--- |
| **Bi-Encoder** | Embedding model that encodes queries and documents into vectors independently for fast sub-millisecond retrieval. |
| **Cross-Encoder** | Model that processes query and document together through joint attention layers, computing precise relevance scores at higher computational cost. |
| **Reciprocal Rank Fusion (RRF)** | Rank-based ensemble algorithm combining ranked lists from different retrievers ($R(d) = \sum \frac{1}{k + r_i(d)}$) without needing normalized scores. |
| **GraphRAG** | Retrieval pattern combining knowledge graphs with vector embeddings to resolve complex multi-hop relational dependencies. |
| **Personalized PageRank (PPR)** | Random walk with restart algorithm concentrating importance scores around specific seed nodes in a graph topology. |
| **Text-to-SQL** | Converting natural language questions into executable relational database queries for structured filtering and mathematical aggregations. |
| **Corrective RAG (CRAG)** | Agentic RAG architecture that evaluates retrieved chunk quality and dynamically triggers query rewrites or alternative retrieval tools. |
| **Self-RAG** | Self-reflective RAG framework utilizing reflection tokens to decide when to retrieve, when to critique, and when to abstain. |
| **Document AI Layout Parser** | Multimodal OCR and layout analysis model detecting headers, tables, lists, and reading order in complex documents. |
| **BigQuery SQL RAG** | In-warehouse retrieval and LLM generation combining `VECTOR_SEARCH` with `AI.GENERATE` directly in SQL statements. |

## Common misconceptions

- ❌ *Misconception:* Dense vector search can answer any enterprise question if the embedding model is large enough.
  - ✅ *Reality:* Dense vector search fails on exact identifiers (error codes, SKU numbers), quantitative aggregations, and multi-hop dependency traversals (demonstrated in Notebook 05 and Notebook 06).
- ❌ *Misconception:* Chunks should always be fixed at 256 or 512 tokens.
  - ✅ *Reality:* Chunk boundaries must align with structural semantics (paragraphs, tables, Markdown sections). Arbitrary boundaries bisect sentences and sever table rows (demonstrated in Notebook 02).
- ❌ *Misconception:* An agentic RAG loop should keep retrying until it finds an answer.
  - ✅ *Reality:* Unbounded retry loops cause infinite execution loops and catastrophic token spend on unanswerable queries. Safe systems enforce query deduplication and strict step budgets (demonstrated in Notebook 06).

## Data and model licenses

| Asset | Source | License |
| :--- | :--- | :--- |
| `sentence-transformers/all-MiniLM-L6-v2` | Hugging Face Hub | Apache-2.0 |
| `bm25s` | GitHub / PyPI | MIT License |
| `networkx` | NetworkX Team | 3-Clause BSD |
| Enterprise Microservices Topology Fixture | Synthetic Curriculum Benchmark | Apache-2.0 |

## Official Documentation Links

| Topic | Official Documentation |
| :--- | :--- |
| **Vertex AI RAG Engine** | [Google Cloud Vertex AI RAG Overview](https://cloud.google.com/vertex-ai/generative-ai/docs/rag-overview) |
| **BigQuery Vector Search & SQL RAG** | [Google Cloud BigQuery Vector Search Guide](https://cloud.google.com/bigquery/docs/vector-search-intro) |
| **Google Search Grounding** | [Google GenAI SDK Web Grounding Documentation](https://cloud.google.com/vertex-ai/generative-ai/docs/grounding/grounding-web) |
| **NetworkX Graph Algorithms** | [NetworkX Link Analysis & PageRank Reference](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.link_analysis.pagerank_alg.pagerank.html) |
| **bm25s Lexical Search** | [bm25s Library Documentation](https://github.com/xhluca/bm25s) |
| **SQLite SQL Specification** | [SQLite Query Language & SELECT Documentation](https://www.sqlite.org/lang_select.html) |

## Grounding

| Tier | Source | What it grounds |
| :--- | :--- | :--- |
| **Tier 1** | `Gemini Enterprise Agent Platform — P1` (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825`) | Vertex AI RAG Engine architecture, corpus creation (`rag.create_corpus`), Document AI Layout Parser vs LLM Parser, `chunk_size=1024`, `chunk_overlap=256`, `RagRetrievalConfig`, and semantic reranking |
| **Tier 1** | `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` (`12841aa1-4b61-4955-9146-ed32fafadf02`) | BigQuery SQL RAG: `AI.GENERATE_EMBEDDING`, `CREATE VECTOR INDEX`, `VECTOR_SEARCH` with `COSINE` distance, and `AI.GENERATE` under `maximum_bytes_billed` |
| **Tier 1** | `BigQuery Docs — P2: Standard SQL, GQL & Query Syntax` (`91f3fc47-304e-490d-9412-2db96ebc2b5e`) | Property graph modeling and graph pattern matching concepts (`GRAPH_TABLE`, transitive path traversal) |
| **Tier 2** | Corrective RAG (CRAG) & Self-RAG Research Papers | Closed-loop state machine architecture, evidence grading, query rewriting, deduplication, and clean abstention |
| **Tier 2** | Official Library Documentation (NetworkX, SQLite, bm25s) | Graph construction, Personalized PageRank power iteration, safe read-only SQL execution, and BM25 token retrieval |
| **Tier 3** | Pre-training memory | Educational storytelling, benchmark design, and glue logic verified by executable unit assertions |

## Go deeper in this repository

- [`workshops/bigquery-graph/`](../../workshops/bigquery-graph/) — Complete 5-module curriculum on ISO GQL property graphs, semantic measures, and enterprise GraphRAG in BigQuery.
- [`workshops/bigquery-ai-ml-bigframes/`](../../workshops/bigquery-ai-ml-bigframes/) — Hands-on workshops covering BigQuery AI, vector search, and BigFrames data pipelines.
- [`demos/da-unstructured-insights/`](../../demos/da-unstructured-insights/) — Unstructured text intelligence using BigQuery AI vector search and Streamlit.
