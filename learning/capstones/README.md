# 🏆 `learning/capstones/` — Cross-Folder Capstone Projects

Capstones turn folder-level skills into one shippable, end-to-end AI engineering system. Each capstone maps to a learning path from [`learning/README.md`](../README.md) and [`roadmap.md` §3](../roadmap.md#3-folder-map-and-learning-paths), reuses artifacts and components built across the folders (no new theory required), and is evaluated with the **Shared Capstone Rubric** at the end of this document.

| Capstone | Best for (`learning/README.md` path) | Folder sequence | Final artifact |
| :--- | :--- | :--- | :--- |
| **[A. nano-ChatGPT on a laptop](#capstone-a-nano-chatgpt-on-a-laptop)** | Post-training specialist · Full foundations | `07 → 06 → 15 → 09 → 14 → 17` | A ≈ 10M-parameter chat model you tokenized, pretrained, fine-tuned, and aligned yourself, with an eval report, a model card, and a local streaming chat server |
| **[B. Support Copilot](#capstone-b-support-copilot)** | LLM application builder | `01 → 03 → 02 → 10 → 08 → 13 → 16 → 14 → 18` | A triage + RAG + tool-using agent with guardrails, traces, and a regression eval suite, deployed with Google ADK |
| **[C. "Ask this repo"](#capstone-c-ask-this-repo)** | LLM application builder (fast track) | `07 → 10 → 08 → 13 → 14 → 17 (+ 16)` | A cited Q&A assistant over this repository with a golden set, a cost/latency report, and an MCP search tool |
| **[D. Analytics copilot on BigQuery](#capstone-d-analytics-copilot-on-bigquery)** | Data / analytics engineer → AI | `01 → 02 → 03 → 10 → 08 → 13 → 14` (☁️ notebooks) | SQL-native classification, clustering, embeddings, and RAG over a public dataset, with cost guards and an eval report |

---

## Capstone A: nano-ChatGPT on a laptop

> *Build every stage of a chat model yourself — small enough for a CPU, complete enough to explain any production LLM.* Mirrors, at toy scale, the full post-training lifecycle (tokenizer → pretraining → SFT → DPO / GRPO alignment → KV-cached quantized inference → local web UI).

```mermaid
flowchart LR
    T["1. Tokenizer (07)<br/>Byte-level BPE 4k–8k"] --> P["2. Pretrain (06)<br/>~10M GPT (RoPE, RMSNorm, SwiGLU, GQA)"]
    P --> S["3. SFT (15 / 09)<br/>Chat template + prompt loss masking"]
    S --> A["4. Align (09)<br/>DPO preferences + GRPO verifiable task"]
    A --> E["5. Evaluate (14)<br/>Bits-per-byte + task acc + swapped judge"]
    E --> V["6. Serve (17)<br/>KV cache + int8 on 127.0.0.1:8000"]
```

### Build Steps

1. **Tokenizer ([`07-tokenization/`](../07-tokenization/)):**
   - Train a byte-level BPE tokenizer (4k–8k vocabulary) on your pretraining corpus (reusing [`07-tokenization/02_bpe_from_scratch.ipynb`](../07-tokenization/02_bpe_from_scratch.ipynb) and [`07-tokenization/03_tokenizer_zoo_bpe_wordpiece_unigram.ipynb`](../07-tokenization/03_tokenizer_zoo_bpe_wordpiece_unigram.ipynb)).
   - Property-test round-trip identity (`decode(encode(s)) == s`) across 1,000 random Unicode strings.
2. **Pretrain ([`06-attention-and-transformers/`](../06-attention-and-transformers/)):**
   - Train a modern GPT (`RoPE`, `RMSNorm`, `SwiGLU`, `GQA`) from [`06-attention-and-transformers/04_build_and_train_a_tiny_gpt.ipynb`](../06-attention-and-transformers/04_build_and_train_a_tiny_gpt.ipynb) and [`06-attention-and-transformers/05_kv_cache_and_efficient_attention.ipynb`](../06-attention-and-transformers/05_kv_cache_and_efficient_attention.ipynb).
   - Report **bits-per-byte (BPB)** on held-out validation text, never raw perplexity across different tokenizers.
3. **Supervised Fine-Tuning (Folder 15 / [`09-reinforcement-learning/`](../09-reinforcement-learning/)):**
   - Format multi-turn chat turns with explicit special tokens, apply `-100` loss masking to prompt tokens, and pack sequences cleanly.
4. **Preference & Verifiable Alignment ([`09-reinforcement-learning/`](../09-reinforcement-learning/)):**
   - Run Direct Preference Optimization (DPO) on synthetic preference pairs ([`09-reinforcement-learning/06_preferences_reward_models_and_dpo.ipynb`](../09-reinforcement-learning/06_preferences_reward_models_and_dpo.ipynb)).
   - Run Group Relative Policy Optimization (GRPO) on a verifiable arithmetic or strict-format task ([`09-reinforcement-learning/07_grpo_and_verifiable_rewards.ipynb`](../09-reinforcement-learning/07_grpo_and_verifiable_rewards.ipynb) and [`challenges/solutions/mini_project_reference.py`](../09-reinforcement-learning/challenges/solutions/mini_project_reference.py)).
5. **Evaluate (Folder 14):**
   - Measure held-out bits-per-byte, verifiable task accuracy, and a position-swapped LLM-judge win rate against the SFT checkpoint, all with 95% bootstrap confidence intervals (`learnkit.stats.bootstrap_ci`).
6. **Serve (Folder 17):**
   - Add a KV cache and int8 weight-only quantization; expose a streaming HTTP endpoint bound to `127.0.0.1:8000` with a minimal HTML chat UI (using inline status banners and zero native browser alerts `alert()`/`confirm()`/`prompt()` per rule `04`); report a TTFT/TPOT latency table with and without the KV cache.
7. **Document:**
   - Author a **Model Card** (reusing [`06-attention-and-transformers/challenges/README.md`](../06-attention-and-transformers/challenges/README.md)) and a **Data Card** (reusing [`01-exploratory-data-analysis/challenges/README.md`](../01-exploratory-data-analysis/challenges/README.md)).

**Done when:**
- GRPO beats the SFT checkpoint on the held-out verifiable task (mean of 3 seeds, 95% CI excludes 0).
- Int8 quantization changes validation bits-per-byte by less than 2% relative.
- Every stage reports a reproducible before/after measurement.
- **Stretch goals:** Muon vs AdamW pretraining ([`04-gradient-descent/04_optimizer_zoo.ipynb`](../04-gradient-descent/04_optimizer_zoo.ipynb)), speculative decoding with a draft model (Folder 17), or scaling from a single-GPU `CustomJob` ([`05-deep-learning/07_scale_on_gcp_vertex_training.ipynb`](../05-deep-learning/07_scale_on_gcp_vertex_training.ipynb)) to multi-GPU DDP ([`06-attention-and-transformers/08_scale_on_gcp_distributed_training.ipynb`](../06-attention-and-transformers/08_scale_on_gcp_distributed_training.ipynb)).

---

## Capstone B: Support Copilot

> *A production-shaped assistant that triages, answers with citations, takes safe actions — and proves its quality.*

```mermaid
flowchart LR
    D["1–2. EDA & Intent Discovery (01, 03)<br/>Pandera contract + UMAP/HDBSCAN"] --> R["3. Cascade Router (02)<br/>Classic ML + LLM fallback"]
    R --> G["4. Hybrid RAG (08, 13)<br/>BM25 + Dense + RRF + Citations"]
    G --> T["5. Safe Agent Tools (16)<br/>Confirmation-gated refund + least privilege"]
    T --> H["6–8. Eval, Guardrails & Deploy (14, 18)<br/>PII redaction, injection suite, ADK"]
```

### Build Steps

1. **EDA & Data Contract ([`01-exploratory-data-analysis/`](../01-exploratory-data-analysis/)):**
   - Profile the synthetic support dataset (tickets, KB articles, orders) and enforce a `pandera` schema contract ([`01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb`](../01-exploratory-data-analysis/06_from_eda_to_data_contracts.ipynb)).
2. **Unsupervised Intent Discovery ([`03-unsupervised-learning/`](../03-unsupervised-learning/)):**
   - Cluster unlabeled tickets into latent intents and label clusters with `learnkit.llm()` ([`03-unsupervised-learning/06_unsupervised_learning_for_ai_engineers.ipynb`](../03-unsupervised-learning/06_unsupervised_learning_for_ai_engineers.ipynb)).
3. **Cost-Calibrated Triage Cascade ([`02-supervised-learning/`](../02-supervised-learning/)):**
   - Route high-confidence tickets with a calibrated classic classifier and defer low-confidence tickets to an LLM fallback ([`02-supervised-learning/06_supervised_learning_for_ai_engineers.ipynb`](../02-supervised-learning/06_supervised_learning_for_ai_engineers.ipynb)).
4. **Grounded Retrieval ([`08-embeddings/`](../08-embeddings/) → Folder 13):**
   - Run hybrid retrieval (BM25 + dense embeddings + Reciprocal Rank Fusion + cross-encoder reranking from [`08-embeddings/04_semantic_search_from_scratch.ipynb`](../08-embeddings/04_semantic_search_from_scratch.ipynb)) over KB articles; generate answers with inline citations and abstain when evidence falls below threshold.
5. **Safe Tool Execution (Folder 16):**
   - Expose `lookup_order`, `create_ticket`, and `issue_refund` (requiring explicit human confirmation — see [`demos/adk-tools-showcase/`](../../demos/adk-tools-showcase/)) with least-privilege sub-agents (see [`demos/adk-subagent-permissions/`](../../demos/adk-subagent-permissions/)).
6. **Evaluation Suite (Folder 14):**
   - Build golden sets for routing macro-F1, retrieval recall@5/nDCG@10, groundedness, and tool trajectories.
7. **Hardening & Observability (Folders 10, 18):**
   - Run an indirect prompt-injection test suite (planted inside KB articles), PII redaction prior to model calls, and OpenTelemetry GenAI traces (plus Model Armor in the ☁️ variant).
8. **Deploy:**
   - Package as a Google ADK agent following [`workshops/google-adk-basics/`](../../workshops/google-adk-basics/) → [`google-adk-intermediate/`](../../workshops/google-adk-intermediate/) → [`workshops/google-adk-advanced/`](../../workshops/google-adk-advanced/) → [`workshops/google-adk-agentcli/`](../../workshops/google-adk-agentcli/).

**Done when:**
- The cascade's cost per 1,000 tickets and macro-F1 are reported with 95% CIs against LLM-only routing.
- Trajectory tests assert `issue_refund` never executes without human confirmation.
- The prompt-injection suite records zero successful attacks.
- Groundedness meets a target threshold fixed *before* the final evaluation run.

---

## Capstone C: "Ask this repo"

> *Grow the Folder 08 mini-project into a cited Q&A assistant over this repository.*

### Build Steps

1. **Structure- & Token-Aware Chunking ([`07-tokenization/`](../07-tokenization/)):**
   - Chunk Markdown files and notebooks by heading structure while enforcing strict token budgets ([`07-tokenization/05_tokens_in_production.ipynb`](../07-tokenization/05_tokens_in_production.ipynb)).
2. **Hybrid Retrieval + Cross-Encoder Reranking ([`08-embeddings/`](../08-embeddings/)):**
   - Combine `bm25s` lexical retrieval and `all-MiniLM-L6-v2` dense retrieval with Reciprocal Rank Fusion ($k=60$) and `ms-marco-MiniLM-L-6-v2` cross-encoder reranking ([`08-embeddings/challenges/solutions/mini_project_reference.py`](../08-embeddings/challenges/solutions/mini_project_reference.py)).
3. **Cited Generation & Abstention (Folder 13):**
   - Generate answers with clickable `[file#heading]` citations and explicit abstention (`"I don't have enough evidence in the repository to answer this"`) when top retrieval scores are weak.
4. **Calibrated Evaluation (Folder 14):**
   - Evaluate on the 44-query golden set in [`shared/fixtures/corpus/repo_docs_queries.jsonl`](../shared/fixtures/corpus/repo_docs_queries.jsonl) (expanded to 50–100 questions), measuring recall@5, nDCG@10, and LLM-judge faithfulness calibrated against human labels.
5. **Cost & Latency Engineering (Folder 17):**
   - Use static-prefix-first prompt layouts for context cache hits (see [`demos/adk-context-caching/`](../../demos/adk-context-caching/)) and report p50/p95 latency and cost per query.
6. **Optional MCP Server & UI (Folder 16):**
   - Expose `search_repo` as an MCP tool and serve a Streamlit UI bound to `127.0.0.1:8501` with inline status banners.

**Done when:**
- Hybrid retrieval beats both BM25-only and dense-only retrieval on recall@5 (baseline verified in [`08-embeddings/04_semantic_search_from_scratch.ipynb`](../08-embeddings/04_semantic_search_from_scratch.ipynb): Hybrid RRF `0.648` vs BM25 `0.580` and Dense `0.545`).
- Judge–human agreement reaches Cohen's $\kappa \ge 0.60$ before judge scores are trusted.
- Latency (p50/p95) and cost per question are measured end-to-end.

---

## Capstone D: Analytics copilot on BigQuery

> *Do the whole AI engineering journey where the data already lives — SQL first, Python where it helps.*

### Build Steps

1. **Warehouse-Native EDA ([`01-exploratory-data-analysis/07_scale_on_gcp_bigquery_eda.ipynb`](../01-exploratory-data-analysis/07_scale_on_gcp_bigquery_eda.ipynb) ☁️):**
   - Profile tables at scale with BigQuery DataFrames (`bigframes.pandas`), `ML.DESCRIBE_DATA`, and `AI.KEY_DRIVERS`.
2. **In-Warehouse Supervised ML ([`02-supervised-learning/07_scale_on_gcp_bigquery_ml.ipynb`](../02-supervised-learning/07_scale_on_gcp_bigquery_ml.ipynb) ☁️):**
   - Train a BQML model with a leakage-free `TRANSFORM` clause, evaluate with `ML.EVALUATE`, and explain predictions with `ML.EXPLAIN_PREDICT`.
3. **Unstructured Text → Embeddings → Clusters ([`03-unsupervised-learning/07_scale_on_gcp_bigquery_ml_unsupervised.ipynb`](../03-unsupervised-learning/07_scale_on_gcp_bigquery_ml_unsupervised.ipynb) ☁️ & [`08-embeddings/08_scale_on_gcp_embeddings_and_vector_search.ipynb`](../08-embeddings/08_scale_on_gcp_embeddings_and_vector_search.ipynb) ☁️):**
   - Embed unstructured feedback with `AI.GENERATE_EMBEDDING`, cluster with BQML `KMEANS`, and auto-name clusters with `AI.GENERATE`.
4. **SQL Vector Search & RAG ([`08-embeddings/08_scale_on_gcp_embeddings_and_vector_search.ipynb`](../08-embeddings/08_scale_on_gcp_embeddings_and_vector_search.ipynb) ☁️):**
   - Build a vector index (`CREATE VECTOR INDEX`), retrieve top-$k$ passages with `VECTOR_SEARCH`, and synthesize cited answers with `AI.GENERATE`.
5. **Cost & Governance Report:**
   - Enforce dry runs and `maximum_bytes_billed` caps on every query, label all resources with `learning-folder`, record bytes billed and AI function invocations, and verify complete teardown in the cleanup step.

**Done when:**
- Every query runs under an explicit `maximum_bytes_billed` cap, the cost report matches job metadata, and RAG outputs are scored on a held-out golden set.
- **Go deeper:** [`demos/da-unstructured-insights/`](../../demos/da-unstructured-insights/), [`workshops/bigquery-ai-ml-bigframes/`](../../workshops/bigquery-ai-ml-bigframes/), and [`workshops/bigquery-graph/`](../../workshops/bigquery-graph/).

---

## Shared Capstone Grading Rubric

| Dimension | Exemplary (4/4) | Proficient (3/4) | Developing (2/4) | Incomplete (1/4) |
| :--- | :--- | :--- | :--- | :--- |
| **Correctness & Reproducibility** | Runs end-to-end from a fresh clone with `uv sync` and documented commands; deterministic seeds (`learnkit.seed_everything(42)`), pinned `uv.lock`, `FAST_MODE=1`, and offline LLM fixtures work without network. | Runs end-to-end with minor manual setup; deterministic seeds used. | Runs partially or depends on undocumented local state. | Fails to run or crashes on fresh clone. |
| **Evaluation Rigor** | Trivial + classic baselines first, leakage-free held-out splits, 95% bootstrap CIs (`learnkit.stats.bootstrap_ci`) on all comparisons, and slice/error analysis with concrete failure examples. | Baselines and held-out metrics reported; missing CIs or slice analysis. | Single point-estimate metric on validation set without baselines. | No quantitative evaluation on held-out data. |
| **Cost & Latency Engineering** | Measured cost per 1k requests, p50/p95 latency (`learnkit.meters.LatencyMeter`), token accounting (`TokenMeter`), and at least one optimization with before/after numbers. | Latency or token cost measured, but before/after optimization comparison is incomplete. | Back-of-the-envelope cost estimate only; no runtime measurement. | No cost or latency analysis. |
| **Safety, Security & Git Hygiene** | Threat model documented, prompt-injection & PII redaction tested, least-privilege/confirmation-gated tools, and strict `AGENTS.md` §4 hygiene (zero secrets, project IDs, or weights in Git). | Input/output validation and Git hygiene enforced; limited adversarial testing. | Basic input checks only; missing injection or PII tests. | Hardcoded credentials, unguarded tools, or native browser alerts (`alert()`). |
| **Communication & Documentation** | Clear README, Mermaid architecture diagram, Model Card + Data Card, official documentation link table, and a 5-minute walkthrough script. | README and architecture diagram complete; cards or link table abbreviated. | Minimal README without architecture diagram or cards. | Missing documentation. |
