# Folder 13 Challenges: Retrieval-Augmented Generation (RAG)

This directory contains coding challenges extending the concepts covered across the Retrieval-Augmented Generation curriculum (Folder 13).
Reference implementations for all challenges and the mini-project are in [`solutions/`](solutions/).

---

## Notebook 01: Naive RAG from Scratch

- 🧩 **Challenge 1 (Dynamic Top-k Thresholding):**
  Implement an adaptive candidate filter that truncates retrieved chunks when cosine similarity drops by more than $\Delta = 0.15$ from the top candidate, preventing low-relevance distractor chunks from polluting the LLM context.
  *Solution Reference:* `solutions/01_solutions.py`

- 🧩 **Challenge 2 (Citation Accuracy Audit):**
  Build an automated citation validator that scans generated answers for bracketed citations `[doc:XYZ]` and verifies that every cited fact appears in the corresponding retrieved chunk.
  *Solution Reference:* `solutions/01_solutions.py`

---

## Notebook 02: Parsing and Chunking

- 🧩 **Challenge 1 (Markdown Structure-Aware Chunker):**
  Implement a hierarchy-aware chunker that splits documents along Markdown headings (`#`, `##`, `###`), preserving header breadcrumbs (e.g. `Architecture > Auth > Tokens`) inside each chunk's metadata.
  *Solution Reference:* `solutions/02_solutions.py`

- 🧩 **Challenge 2 (Table Preservation Validator):**
  Build a table parser that detects Markdown and HTML table boundaries and guarantees that tabular rows are never bisected by arbitrary token length boundaries.
  *Solution Reference:* `solutions/02_solutions.py`

---

## Notebook 03: Advanced Retrieval

- 🧩 **Challenge 1 (Reciprocal Rank Fusion Parameter Tuning):**
  Sweep the RRF smoothing constant $k \in [10, 30, 60, 100]$ across hybrid dense and BM25 search results to determine optimal rank stability on domain-specific technical queries.
  *Solution Reference:* `solutions/03_solutions.py`

- 🧩 **Challenge 2 (Hypothetical Document Embeddings - HyDE):**
  Implement a zero-shot HyDE generator that drafts a hypothetical passage for an incoming query, embeds the passage, and measures retrieval recall gains over raw query embedding.
  *Solution Reference:* `solutions/03_solutions.py`

---

## Notebook 04: RAG Evaluation

- 🧩 **Challenge 1 (Faithfulness & Groundedness Autorater):**
  Implement a deterministic NLI / claim-decomposition judge that extracts atomic propositions from an answer and checks entailment against the retrieved context chunks.
  *Solution Reference:* `solutions/04_solutions.py`

- 🧩 **Challenge 2 (Golden Set Regression Harness):**
  Build a CI-ready evaluation suite that computes Mean Reciprocal Rank (MRR), Hit Rate@k, and Faithfulness across a 50-query golden set, failing if performance degrades.
  *Solution Reference:* `solutions/04_solutions.py`

---

## Notebook 05: GraphRAG and Structured Retrieval

- 🧩 **Challenge 1 (Cycle-Safe Path Tracer with Hop Weights):**
  Extend reverse dependent traversal in a `networkx.MultiDiGraph` to trace all exact causal paths between seed and target nodes while avoiding infinite loops in cyclic architectures.
  *Solution:* [`solutions/05_solutions.py`](solutions/05_solutions.py)

- 🧩 **Challenge 2 (Text-to-SQL Schema Drift Guard):**
  Implement an automated schema inspector that inspects database catalogs (`sqlite_master` / `INFORMATION_SCHEMA`) and refuses queries referencing non-existent tables or columns.
  *Solution:* [`solutions/05_solutions.py`](solutions/05_solutions.py)

---

## Notebook 06: Agentic RAG and Corrective Loops

- 🧩 **Challenge 1 (Adaptive Confidence Calibrator):**
  Implement an adaptive relevance threshold calculator that raises the bar for exact identifiers (error codes, flags) and loosens constraints for exploratory natural language queries.
  *Solution:* [`solutions/06_solutions.py`](solutions/06_solutions.py)

- 🧩 **Challenge 2 (Multi-Step Sub-Query Decomposer):**
  Extend the agentic state machine to decompose compound analytical queries into sequential SQL aggregations and targeted document retrievals.
  *Solution:* [`solutions/06_solutions.py`](solutions/06_solutions.py)

---

## 🎯 Mini-Project: Enterprise Hybrid RAG & Corrective Router

Build an end-to-end multi-engine retrieval system combining **Dense Vector Search**, **BM25 Lexical Matching**, **GraphRAG Subgraph Traversal**, and **Text-to-SQL Analytics** with an autonomous **Corrective State Machine** enforcing strict step budgets, query deduplication, citation generation, and clean abstention.

- **Reference Implementation:** [`solutions/mini_project_reference.py`](solutions/mini_project_reference.py)
