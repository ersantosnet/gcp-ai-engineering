# 🧭 `learning/` Roadmap — Applied AI Engineering, One Concept at a Time

> **Learn every core AI concept by building it from scratch, breaking it on purpose, applying it the way production AI systems do — and then scaling it on Google Cloud.**

| | |
| :--- | :--- |
| **Status** | 📝 Proposal **v2** — for review. Merges a second-AI review (⚡ express path, learning tracks, a dedicated attention-and-transformers folder, an NLP-foundations folder) into v1 — see [What changed in v2](#what-changed-in-v2). No sub-folders or notebooks have been scaffolded yet. |
| **Date** | 2026-10-17 |
| **Audience** | Engineers moving into **applied AI engineering**: comfortable with Python, rusty on math, want intuition *and* working code |
| **Format** | Per folder: a concept `README.md` + **6–8 runnable notebooks** (≈45–75 min each, three of them marked ⚡ **express**) + challenges with solutions |
| **Stack** | NumPy (from scratch) → scikit-learn 1.9 / **PyTorch** (primary) → Hugging Face · Gymnasium · TRL → Google Cloud (BigQuery, Gemini API, Gemini Enterprise Agent Platform) |
| **Compute** | Cloudtop **CPU-first** (tiny models, small datasets, `FAST_MODE`); GPU/TPU only in optional or ☁️ notebooks |
| **Plan format** | Satisfies the 8-part plan anatomy of `01-agentic-workflow-and-planning.md` — see [How to read this roadmap as a plan](#how-to-read-this-roadmap-as-a-plan) |

---

## TL;DR — The Nine Core Folders

| # | Folder | Core question | Signature "build it yourself" artifact | Notebooks |
| :---: | :--- | :--- | :--- | :---: |
| 01 | [`01-exploratory-data-analysis/`](#folder-01-exploratory-data-analysis) | What is really in this data, and can I trust it? | A reusable EDA checklist that ends in an **executable data contract** | 7 |
| 02 | [`02-supervised-learning/`](#folder-02-supervised-learning) | How do models learn from labeled examples — and will they generalize? | kNN, linear/logistic regression, CART and gradient boosting from scratch → a **cost-aware ticket and LLM-tier router** | 7 |
| 03 | [`03-unsupervised-learning/`](#folder-03-unsupervised-learning) | What structure exists when nobody gave us labels? | k-means, DBSCAN, GMM-EM and PCA from scratch → **intent discovery** from chat logs | 7 |
| 04 | [`04-gradient-descent/`](#folder-04-gradient-descent-and-optimization) | How does "learning" actually happen? | An **autograd engine**, an optimizer zoo (SGD → AdamW → Muon) and a training-run debugger | 7 |
| 05 | [`05-deep-learning/`](#folder-05-deep-learning) | How do deep networks learn representations — and how do I ship one? | NumPy MLP → PyTorch → CNNs and autoencoders → an **exported, benchmarked model artifact** | 7 |
| 06 | [`06-attention-and-transformers/`](#folder-06-attention-and-transformers) | How does attention work, and how does a transformer become a language model? | Attention, RoPE and MoE from scratch → a **tiny GPT trained on CPU** → KV-cache and scaling napkin math | 8 |
| 07 | [`07-tokenization/`](#folder-07-tokenization) | How does text become integers — and what breaks because of it? | A **byte-level BPE tokenizer** from scratch + a token-cost auditor | 7 |
| 08 | [`08-embeddings/`](#folder-08-embeddings) | How do we turn meaning into vectors and search millions of them fast? | word2vec, contrastive sentence embeddings, **hybrid search** and an ANN index from scratch | 8 |
| 09 | [`09-reinforcement-learning/`](#folder-09-reinforcement-learning) | How do agents learn from rewards — and how are LLMs aligned with them? | Bandits and LinUCB routing → Q-learning → DQN/PPO → **DPO and GRPO on your own tiny GPT** | 8 |
| ➕ | [`10`–`20`, `00` (suggested)](#6-suggested-additional-folders) | What else turns ML knowledge into AI-engineering skill? | **NLP foundations** (first), then LLM internals, prompt and context engineering, RAG, evaluation, fine-tuning, agents, inference, guardrails/LLMOps, dataset engineering, multimodal, and an optional math primer | 6–7 each |

**Core total:** 66 notebooks (≈ 60–80 hours) — or the ⚡ **express path**: 27 notebooks (3 per folder, ≈ 25–32 hours) plus 9 optional ☁️ notebooks. Every folder's **last** notebook is "☁️ Scale it on Google Cloud"; everything before it is vendor-neutral and runs on a CPU.

---

## Table of Contents

0. [Source Attribution and Grounding Status](#0-source-attribution-and-grounding-status)
1. [Design Decisions](#1-design-decisions)
2. [The Learning Method: See, Build, Break, Apply, Scale](#2-the-learning-method-see-build-break-apply-scale)
3. [Folder Map and Learning Paths](#3-folder-map-and-learning-paths)
4. [Repository Layout and Environment](#4-repository-layout-and-environment)
5. [Core Folders 01 to 09](#5-core-folders-01-to-09)
6. [Suggested Additional Folders](#6-suggested-additional-folders)
7. [Capstone Projects](#7-capstone-projects)
8. [Grounding Gaps and New NotebookLMs to Build](#8-grounding-gaps-and-new-notebooklms-to-build)
9. [Phased Build Plan with Per-Phase Test Plans](#9-phased-build-plan-with-per-phase-test-plans)
10. [Files Expected to Change](#10-files-expected-to-change)
11. [Quality Gates and Definition of Done](#11-quality-gates-and-definition-of-done)
12. [Performance, Security, Cost and Scalability](#12-performance-security-cost-and-scalability)
13. [Limitations and Alternative Implementations](#13-limitations-and-alternative-implementations)
14. [Reference Library](#14-reference-library)

### How to read this roadmap as a plan

| Plan section (rule 01) | Where in this document |
| :--- | :--- |
| 1. Source Attribution & Grounding Status | [§0](#0-source-attribution-and-grounding-status) |
| 2. What We Want to Do | [TL;DR](#tldr--the-nine-core-folders) + [§1](#1-design-decisions) |
| 3. How We Want to Do It | [§2](#2-the-learning-method-see-build-break-apply-scale), [§3](#3-folder-map-and-learning-paths), [§4](#4-repository-layout-and-environment), plus per-folder designs in [§5](#5-core-folders-01-to-09)–[§6](#6-suggested-additional-folders) |
| 4. Granular Phased Plan (with per-phase Test Plans) | [§9](#9-phased-build-plan-with-per-phase-test-plans) |
| 5. Files Expected to Change | [§10](#10-files-expected-to-change) |
| 6. Tests to Verify Changes | [§9](#9-phased-build-plan-with-per-phase-test-plans) test plans + [§11](#11-quality-gates-and-definition-of-done) |
| 7. Performance, Security, and Scalability Concerns | [§12](#12-performance-security-cost-and-scalability) |
| 8. Limitations & Alternative Implementation Suggestions | [§13](#13-limitations-and-alternative-implementations) |

---

## 0. Source Attribution and Grounding Status

> [!NOTE]
> Verified against: Python 3.12, NumPy 2.5.3, SciPy 1.18.1, pandas 3.0.6, scikit-learn 1.9.1, PyTorch 2.14.1, Transformers 5.19.0, google-genai 2.31.0, and the official documentation linked below. Across v1 and v2, 37 targeted queries across the Tier 1 knowledge bases below grounded the curriculum, and every external design input was re-checked against Tier 1 or Tier 2 sources.

| Tier | Source | What it grounds (folders) |
| :--- | :--- | :--- |
| **Tier 1** | NotebookLM `Scikit-Learn: Preprocessing, Pipelines & Metrics` (`cfcd4add-daa0-4799-a6bb-4d71b6f521bc`) | EDA transformers, imputers and doc examples (01); text vectorizers, default `token_pattern`, hashing trick, bag-of-words limits (07, 08, 10) |
| **Tier 1** | NotebookLM `Scikit-Learn: Supervised Learning & Examples` (`e0e1812b-a97e-4234-840a-c25fd8a04028`) | Supervised learning path and `*Display` classes (02); `SGD*`, `MLP*` and `LogisticRegression` solvers (04); MLPs and the "not intended for large-scale applications, no GPU support" warning (05) |
| **Tier 1** | NotebookLM `Scikit-Learn: Unsupervised Learning & Decomposition` (`2f1e3943-ddf9-4bd4-96df-30aa7fb29d3d`) | Clustering, decomposition and outlier-detection gallery examples (03) |
| **Tier 1** | NotebookLM `Scikit-Learn: Release Notes, Dev & Applications` (`9aaa2c80-cb83-4671-a340-343b4898c25a`) | 1.4 → 1.9 features used throughout (02, 03, 04) |
| **Tier 1** | NotebookLM `Building LLMs` (`ac67d8d6-58c1-4a3c-b4f9-44d2281de43c`) | Ultra-Scale Playbook memory/FLOP/parallelism math and optimizer/LR practice (04, 06); attention FLOPs and memory, FlashAttention tiling with online softmax, MHA/MQA/GQA/MLA KV-cache formulas, RoPE, SwiGLU sizing and MoE routing / load balancing / expert parallelism (06); vocabulary-size trade-offs and FineWeb token counting (07); FineWeb/FineWeb-Edu curation (01, 19); inference efficiency and DCGM GPU telemetry (17) |
| **Tier 1** | NotebookLM `Google ADK + AI Engineering` (`d62a5c59-f34a-41f2-b678-0a98c6c50a5f`) | Gemini token accounting and context caching (07); Gemini Embeddings API and the hybrid-search notebook (08); prompting vs RAG vs fine-tuning framework (09, 15); when small encoders, classifiers and BM25 beat an LLM call, distillation, cascades and pre-LLM PII sanitization (10); serving economics — cost per token, MFU vs MBU, batching, TTFT/TPOT/goodput and Standard / Flex / Priority / Batch tiers (17); Chip Huyen's *AI Engineering* chapter map, evaluation practices and Gemini generation controls (11–18) |
| **Tier 1** | NotebookLM `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` (`12841aa1-4b61-4955-9146-ed32fafadf02`) | All BigQuery ☁️ notebooks: BigFrames EDA, BQML supervised/unsupervised models and optimizer options, embeddings and vector search, tuned remote models (01–04, 08, 09); `ML.UNDERSTAND_TEXT`, `ML.TRANSLATE`, `ML.PROCESS_DOCUMENT` remote models and `AI.GENERATE` structured extraction with `output_schema` (10) |
| **Tier 1** | NotebookLM `Apache Spark ML & PySpark ML` (`5d109c20-3294-4e42-9e5d-4b566ef57f6f`) | Spark text featurization pipeline (07); `Word2Vec` and LSH similarity joins (08) |
| **Tier 1** | NotebookLM `Gemini Enterprise Agent Platform — P1` (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825`) | RAG Engine and Agent Retrieval (08, 13); supervised, preference and reinforcement tuning plus Model Garden (09, 15); custom training, Model Registry, online endpoints, batch prediction and cleanup (05, 06); evaluation and observability (14, 18) |
| **Tier 1** | NotebookLM `Google Cloud Model Armor` (`1eea1bff-0654-47ca-8944-b662f612326a`) | Prompt/response sanitization, templates and floor settings (10, 18) |
| **Tier 2** | Official documentation & web search | Gymnasium API, Stable-Baselines3, Hugging Face TRL and PEFT, Google Tunix, Gemma / EmbeddingGemma model cards, Gemini API (`LocalTokenizer`, embeddings), PyTorch, Flax NNX, Keras 3, `uv` dependency groups and the PyTorch CPU index, `nbmake`, skrub, Karpathy's micrograd / minbpe / nanoGPT / nanochat, Muon, the MCP specification, OpenTelemetry GenAI semantic conventions, OWASP Top 10 for LLM Applications. **v2 additions (verified by web search):** ModernBERT, SetFit and GLiNER (papers and repositories), the Hugging Face token-classification guide, seqeval, bm25s, Microsoft Presidio, Jurafsky & Martin's *SLP3*, makemore, `torch.export` and ONNX Runtime, the online-softmax, sparse-MoE, Switch Transformers, Mixtral, VAE, LinUCB and LLaVA papers, *Making Deep Learning Go Brrrr*, *How to Scale Your Model*, and the BigQuery / Agent Platform doc URLs (checked against the local manifests in `docs/url-manifests/`) |
| **Tier 3** | Pre-training memory | Pedagogical sequencing, notebook anatomy, exercise and "break-it" designs, the ⚡ express-path picks, the v2 notebook designs for Folders 05, 06 and 10, CPU runtime estimates (validated in Phase 1 of [§9](#9-phased-build-plan-with-per-phase-test-plans)) |

> [!WARNING]
> **Registry drift and grounding gaps found while researching**
> 1. **Stale scikit-learn notebook IDs:** `.gemini/rules/02-grounding-and-notebooklm.md` §3 lists `d0fc2eb6…`, `c8505f06…`, `07a14f66…`, `8a885c48…` and `bf5fc5a8…`, which no longer appear in `notebooklm list`. This roadmap used the live IDs above; updating the rule is proposed in [§10](#10-files-expected-to-change) (not done).
> 2. **The Smol Training Playbook is not really in NotebookLM:** its sources in *Building LLMs* contain only placeholder metadata, so SmolLM3-specific claims (NoPE/RNoPE, APO, on-policy distillation) are **Tier 2 only**. Re-add the full playbook ([§8](#8-grounding-gaps-and-new-notebooklms-to-build)).
> 3. **No NotebookLM yet** for Gymnasium / SB3 / TRL / Tunix, PyTorch / JAX, or Hugging Face tokenizers / transformers / modern encoders (ModernBERT, SetFit, GLiNER) — those parts are Tier 2 ([§8](#8-grounding-gaps-and-new-notebooklms-to-build) proposes building them with the `wget-url-extractor` skill).
> 4. **Fast-moving names:** Gemini/Gemma model IDs, preview features (e.g., `gemini-embedding-2` task prefixes) and token-rate rules change often. Notebooks must read `GEMINI_MODEL` / `EMBEDDING_MODEL` from `.env` and link to the live docs instead of hard-coding them.

---

## 1. Design Decisions

These were agreed with you before writing v1 (A1–A4) and v2 (A5–A8):

| # | Decision | Choice | Consequence for every folder |
| :---: | :--- | :--- | :--- |
| A1 | Framework | **NumPy from scratch first → PyTorch primary**; optional JAX (Flax NNX) and Keras 3 comparison sidebars | Each concept is built by hand before a library is used; parity asserts prove the hand-built version matches the library |
| A2 | Compute | **Cloudtop CPU-first** with tiny models and datasets; optional GPU/TPU scale-up | Each notebook finishes in ≤ 10 min with `FAST_MODE=1`; GPUs appear only in optional cells and ☁️ notebooks |
| A3 | Relationship to `workshops/` | **`learning/` is fully self-contained**; overlap with workshops is fine | Links to [`workshops/`](../workshops/) and [`demos/`](../demos/) are "go deeper" extras, never prerequisites |
| A4 | Cloud | **Vendor-neutral core + one "☁️ Scale it on Google Cloud" notebook per folder** | GCP credentials are needed only for the last notebook of each folder |
| A5 | Folder naming and order | **Two-digit numbered kebab-case folders** (`01-exploratory-data-analysis/`, …), like every workshop in this repo; folder order = learning order | Core folders 01–09, suggested folders 10–20 plus the optional `00-math-for-ai/`; cross-references read "Folder NN" |
| A6 | Attention and transformers | **A dedicated core folder, `06-attention-and-transformers/`**; Folder 05 keeps MLPs, CNNs, autoencoders and "notebook → model artifact" | Tokenization (07) and RL (09) build on the tiny GPT from Folder 06 — the same order as Karpathy's *Zero to Hero* (GPT first, then the tokenizer) |
| A7 | NLP foundations | **`10-nlp-foundations/` is the first suggested folder**, right after the core | Classic NLP (n-grams, BM25, NER, modern encoders, PII redaction) sits between the core and the LLM-systems folders it supports |
| A8 | Express path | **Three ⚡ notebooks per folder** — mechanics (from scratch) → library (+ break-it) → applied AI-engineering case study — plus the optional ☁️ notebook, **marked inside** the full sequence | No duplicate notebooks; every ⚡ notebook must run standalone (quality gate Q17) |

> [!TIP]
> **How `learning/` differs from `workshops/`.** Workshops such as [`workshops/machine-learning/`](../workshops/machine-learning/) teach a product or library API end to end. `learning/` teaches **concepts from first principles** and asks two questions in every folder: *"How does this work, step by step in code?"* and *"Where does an AI engineer use it in LLM, RAG, agent and production systems?"* Workshops remain optional "go deeper" links (decision A3).

### What changed in v2

v2 merges a second-AI review of v1. You asked to keep the extra folders and the external references, and liked the express path. Everything adopted below was re-grounded first (see [§0](#0-source-attribution-and-grounding-status)).

| From the second review | Decision | Where it shows up in v2 |
| :--- | :--- | :--- |
| A 3-stage progression per folder (mechanics → libraries → applied case study) | ✅ Adopted as the **⚡ express path** | Three ⚡ picks per folder ([The express path](#the-express-path)); the full 6–8-notebook folders stay |
| Learning tracks | ✅ Adopted | Four tracks in the [§3](#3-folder-map-and-learning-paths) map and in the future `learning/README.md` index |
| Attention and transformers as their own folder | ✅ Adopted (A6) | New core [Folder 06](#folder-06-attention-and-transformers) — attention, RoPE, efficient attention, model families, MoE and the tiny GPT |
| An NLP folder (n-grams, TF-IDF/BM25, NER, encoders) | ✅ Adopted (A7) | New suggested [Folder 10](#suggested-folder-10-nlp-foundations-priority-a) — adds ModernBERT, SetFit, GLiNER, a PII-redaction pipeline and BigQuery `ML.UNDERSTAND_TEXT` |
| "How this differs from `workshops/`" | ✅ Adopted | The tip above |
| An LLM-tier prompt router; permutation importance + partial dependence | ✅ Adopted | 02/06 (with a *measured* p95 latency target) and 02/03 (the pairing required by repo rule `03`) |
| Contextual bandits for routing; PQ asymmetric distance; tokenizer fertility on math | ✅ Adopted | 09/01 (LinUCB), 08/05 (ADC), 07/03 |
| A serving-economics simulator; a roofline plot; a LLaVA-style projection adapter | ✅ Adopted | 17/06, 17/01 and 20/02 |
| Autoencoders/VAE and "notebook → model artifact" (ONNX) in deep learning | ✅ Adopted | 05/05 and 05/06 |
| Only three notebooks per folder | ❌ Not adopted | Too shallow for calibration, ANN indexes and LLM RL — the express path gives the same speed without losing depth |
| "The Smol Training Playbook is grounded in NotebookLM" | ❌ Not adopted | Our check found placeholder sources only; the [§0](#0-source-attribution-and-grounding-status) warning stays |
| Specific latency claims (e.g., a sub-5 ms router) | ⚠️ Reframed | Stated as targets to **measure** in the notebook, never as facts |
| Scaffold every folder now | ⏸️ Deferred | Scaffolding is Phase 0 of [§9](#9-phased-build-plan-with-per-phase-test-plans) and needs your approval |

**Guiding principles**

1. **Build before you borrow.** Hand-build in NumPy, then prove parity with the library (`np.testing.assert_allclose`).
2. **Small but real.** Real datasets and real libraries at laptop scale — a 1–10M-parameter GPT you actually train, not pseudo-code.
3. **Every concept ends in production.** Each notebook closes with "🏭 Where this shows up in an AI system" (routers, guardrails, RAG, evals, fine-tuning, cost).
4. **Failure is the curriculum.** Every notebook has a 💥 *Break-it lab*; seeded bugs teach debugging faster than happy paths.
5. **Tell a story with data.** Every code cell is followed by a short markdown interpretation; baselines first; bootstrap confidence intervals and slice analysis whenever models are compared.
6. **Leakage-free by default.** Split before fitting; preprocessing lives inside `Pipeline` + `ColumnTransformer` (repo rule `03`).
7. **Cost-aware.** Token, latency and cost meters appear wherever an API or cloud resource is used.

---

## 2. The Learning Method: See, Build, Break, Apply, Scale

| Beat | What the learner does | Example — Folder 04 (gradient descent) |
| :--- | :--- | :--- |
| 👀 **See** | Build intuition from one picture or analogy, then **predict** the outcome before running anything | "Which learning rate reaches the valley first?" — write a guess, then watch the contour animation |
| 🛠️ **Build** | Implement the idea from scratch in NumPy in small, tested steps | A 15-line `gradient_descent()` with `assert` checks on a quadratic bowl |
| 💥 **Break** | Inject a failure on purpose and diagnose it | Learning rate above `2/λ_max` → divergence; unscaled features → zig-zag |
| 🏭 **Apply** | Use the production library and connect it to AI-engineering practice | `torch.optim.AdamW` with warmup + cosine decay; read a real fine-tuning loss curve |
| ☁️ **Scale** | Run the same idea on managed infrastructure | BigQuery ML `ML.TRAINING_INFO` loss curves; a Vizier hyperparameter-tuning job |

### Notebook anatomy (every notebook)

```text
0. Header card ── goals · time (45–75 min) · CPU budget · prerequisites · `uv sync --group <name>` · FAST_MODE
1. 🧠 Intuition ── one picture, one analogy, no jargon
2. 🔮 Predict ──── the learner writes a guess in a cell before running the experiment
3. 🛠️ Build ────── from-scratch implementation in small functions + `assert` checks (NumPy first)
4. 🔬 Verify ───── parity with the library (np.testing.assert_allclose / identical predictions)
5. 🎛️ Play ─────── ipywidgets sliders or animations to explore hyperparameters
6. 💥 Break-it ─── a seeded failure + "diagnose it" prompt + the fix
7. 🏭 Production ─ where this concept appears in LLM / agent / data systems
8. ✅ Self-check ── 3–5 questions + 2 challenges (solutions in challenges/solutions/)
9. 📚 Go deeper ── official documentation table, papers, NotebookLM prompts to ask
```

### Folder `README.md` template

1. **Core question** and a 60-second plain-English explanation.
2. **Concept map** (Mermaid) showing how the notebooks connect.
3. **Why an AI engineer cares** — three concrete production scenarios.
4. **Notebook table** with time estimates, prerequisites and the three ⚡ express picks.
5. **Glossary** and **common misconceptions**.
6. **Official Documentation Links** table (same spirit as the scikit-learn link tables required in `workshops/machine-learning/`).
7. **Grounding block** listing the Tier 1 / Tier 2 sources used for that folder.

### NotebookLM study companions (optional)

Each folder can get its own NotebookLM study notebook (folder README + notebooks + official docs) to generate an **Audio Overview**, **quiz**, **flashcards**, a **mind map** or a **slide deck** with the [`notebooklm-py`](https://github.com/teng-lin/notebooklm-py) CLI (`notebooklm generate <audio|quiz|flashcards|mind-map|slide-deck> -n <notebook_id>`, via the global `notebooklm` skill) — a cheap way to add spaced repetition on top of the hands-on work.

### The express path

Short on time? Every folder marks **three ⚡ notebooks** that tell the folder's whole story in about 40% of the time:

1. **Mechanics** — build the core idea from scratch.
2. **Library + break-it** — the production library, plus the failure every practitioner eventually hits.
3. **Applied** — the AI-engineering case study where the concept earns its place.

**Rules**

- The ⚡ marks sit **inside** the full sequence — there are no separate "lite" notebooks, so switching from express to full later costs nothing.
- The ☁️ notebook stays optional and is never marked ⚡.
- **Every ⚡ notebook runs standalone** (quality gate Q17). It may assume the *concepts* of earlier notebooks, but not their *files*: anything it needs — a checkpoint, a dataset, an index — is downloaded from a public source or rebuilt in a short cell. Example: when the Folder 06 tiny-GPT checkpoint is missing, 09/06 (DPO) runs a 2-minute micro-training cell or falls back to the public `SmolLM2-135M`.
- Suggested folders (10–20) carry **provisional** ⚡ marks in [§6](#6-suggested-additional-folders), confirmed when each folder is designed in detail (Phase 8+). Folder 00 (math primer) has no express subset — dip into it when a notebook asks.

**Core ⚡ picks** (`.ipynb` omitted)

| Folder | ⚡ Mechanics | ⚡ Library + break-it | ⚡ Applied |
| :--- | :--- | :--- | :--- |
| [01 EDA](#folder-01-exploratory-data-analysis) | `01_first_look_and_eda_checklist` | `03_missingness_and_data_quality` | `05_eda_for_text_and_llm_datasets` |
| [02 Supervised](#folder-02-supervised-learning) | `02_linear_and_logistic_regression_from_scratch` | `05_generalization_cv_and_model_selection` | `06_supervised_learning_for_ai_engineers` |
| [03 Unsupervised](#folder-03-unsupervised-learning) | `01_kmeans_from_scratch` | `03_dimensionality_reduction_pca_tsne_umap` | `06_unsupervised_learning_for_ai_engineers` |
| [04 Gradient descent](#folder-04-gradient-descent-and-optimization) | `01_derivatives_and_downhill_intuition` | `05_lr_schedules_batch_size_and_stability` | `06_debugging_training_runs` |
| [05 Deep learning](#folder-05-deep-learning) | `01_neural_network_from_scratch_numpy` | `02_pytorch_fundamentals` | `06_from_notebook_to_model_artifact` |
| [06 Attention and transformers](#folder-06-attention-and-transformers) | `02_self_attention_masks_and_multi_head` | `04_build_a_tiny_gpt_on_cpu` | `07_memory_compute_and_scaling_laws` |
| [07 Tokenization](#folder-07-tokenization) | `02_bpe_from_scratch` | `03_tokenizer_zoo_bpe_wordpiece_unigram` | `05_tokens_in_production` |
| [08 Embeddings](#folder-08-embeddings) | `01_from_one_hot_to_dense_vectors` | `03_contextual_and_sentence_embeddings` | `04_semantic_search_from_scratch` |
| [09 Reinforcement learning](#folder-09-reinforcement-learning) | `01_bandits_and_exploration` | `05_policy_gradients_and_ppo` | `06_preferences_reward_models_and_dpo` |

**Express total:** 27 notebooks ≈ 25–32 hours — about 5–6 weeks at 5–6 h/week — plus up to 9 optional ☁️ notebooks.

---

## 3. Folder Map and Learning Paths

```mermaid
flowchart LR
    subgraph T1["Track 1: Data and classical ML"]
        EDA["01 EDA"]
        SUP["02 Supervised"]
        UNS["03 Unsupervised"]
        GD["04 Gradient Descent"]
    end
    subgraph T2["Track 2: Deep learning and model internals"]
        DL["05 Deep Learning"]
        ATT["06 Attention and Transformers"]
        TOK["07 Tokenization"]
        EMB["08 Embeddings"]
        RL["09 Reinforcement Learning"]
    end
    subgraph T3["Track 3: LLM applications (suggested)"]
        NLP["10 NLP Foundations"]
        LLM["11 LLM Internals"]
        PCE["12 Prompt and Context Eng."]
        RAG["13 RAG"]
        EVAL["14 Evaluation"]
        AGT["16 Agents and Tool Use"]
    end
    subgraph T4["Track 4: Adapting, serving and operating (suggested)"]
        FT["15 Fine-tuning and Post-training"]
        INF["17 Inference and Serving"]
        SEC["18 Guardrails and LLMOps"]
        DATA["19 Dataset Engineering"]
        MM["20 Multimodal AI"]
    end
    MATH["00 Math for AI (optional primer)"]

    EDA --> SUP
    EDA --> UNS
    SUP --> GD
    GD --> DL
    DL --> ATT
    ATT --> TOK
    TOK --> EMB
    UNS --> EMB
    SUP --> RL
    ATT --> RL

    MATH -.-> GD
    TOK -.-> NLP
    TOK -.-> LLM
    LLM -.-> PCE
    EMB -.-> RAG
    NLP -.-> RAG
    PCE -.-> RAG
    RAG -.-> EVAL
    EVAL -.-> AGT
    RL -.-> FT
    LLM -.-> INF
    AGT -.-> SEC
    EMB -.-> DATA
    EMB -.-> MM
```

Solid arrows connect the nine core folders (Tracks 1–2). Dotted arrows show the main prerequisite of each suggested folder (Tracks 3–4); the full "builds on" list is in [§6](#6-suggested-additional-folders). Folder 00 is an optional math primer you can dip into from any folder.

Effort estimates assume ≈ 1 hour per notebook at 5–6 hours per week.

| Learning path | Sequence | Approx. effort |
| :--- | :--- | :--- |
| **Full foundations** (recommended) | 01 → 02 → 03 → 04 → 05 → 06 → 07 → 08 → 09 (all 66 notebooks) | ≈ 11–14 weeks |
| **⚡ Express track** | The 27 ⚡ notebooks of 01 → 09, in order ([The express path](#the-express-path)) | ≈ 5–6 weeks |
| **LLM application builder** (fast track) | 01 (nb 1, 5) → 02 (nb 4, 6) → 04 (nb 1, 3), then the ⚡ notebooks of 06 → 07 → 08 → 10 → 11 → 12 → 13 → 14 → 16 | ≈ 6–7 weeks |
| **Post-training specialist** | 04 ⚡ → 05 ⚡ → **06 (all)** → 07 ⚡ → **09 (all)** → **15 (all)** → 14 ⚡ → 17 ⚡ | ≈ 6–7 weeks |
| **Data / analytics engineer → AI** | 01, 02 and 03 (all notebooks) → 08 ⚡ → 10 ⚡ → every remaining ☁️ BigQuery notebook → 13 ⚡ → 14 ⚡ | ≈ 6–7 weeks |

---

## 4. Repository Layout and Environment

```text
learning/
├── README.md                         # index: what to learn, in which order, how to run
├── roadmap.md                        # this document
├── pyproject.toml                    # ONE uv project for all folders, with dependency groups
├── uv.lock
├── .env.example                      # placeholders only (GOOGLE_CLOUD_PROJECT=my-project-id, GEMINI_MODEL=..., HF_TOKEN=hf_xxx)
├── shared/
│   └── learnkit/                     # tiny helper package (do NOT name it lib/ — root .gitignore ignores every lib/)
│       ├── seed.py                   # seed_everything(42): random, numpy, torch
│       ├── checks.py                 # parity asserts, "expect this to fail" helpers
│       ├── data.py                   # cached dataset loaders → learning/.cache/
│       ├── plots.py                  # consistent style, animations, headless-safe
│       ├── llm.py                    # thin llm() wrapper: local HF / Ollama model or Gemini API (from .env)
│       └── meters.py                 # token, latency and cost meters
├── 01-exploratory-data-analysis/
│   ├── README.md                     # concept explainer (template in §2)
│   ├── 01_first_look_and_eda_checklist.ipynb
│   ├── ...
│   ├── 07_scale_on_gcp_bigquery_eda.ipynb
│   ├── challenges/                   # exercises + solutions/
│   └── assets/                       # small images and diagrams only
├── 02-supervised-learning/ … 09-reinforcement-learning/   # core folders, same structure (Phases 1–6)
├── 10-nlp-foundations/ … 20-multimodal-ai/, 00-math-for-ai/   # suggested folders, same structure (Phase 8+)
└── .cache/                           # datasets, model weights, checkpoints (git-ignored)
```

**`pyproject.toml` sketch** (versions resolved and pinned by `uv.lock`; every new dependency passes the SecureCoder `scan_dependencies` check first):

```toml
[project]
name = "learning"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = ["numpy", "pandas", "matplotlib", "scikit-learn>=1.9", "ipykernel", "ipywidgets", "tqdm"]

[dependency-groups]
eda           = ["skrub", "seaborn", "pandera", "polars", "pyarrow", "scipy"]
deep-learning = ["torch", "torchvision", "safetensors", "tensorboard", "onnx", "onnxruntime"]
tokenization  = ["tiktoken", "tokenizers", "sentencepiece", "transformers"]
embeddings    = ["sentence-transformers", "faiss-cpu", "umap-learn", "bm25s", "datasketch"]
rl            = ["gymnasium", "stable-baselines3", "trl", "peft", "datasets"]
nlp           = ["setfit", "seqeval", "gliner"]   # added with Folder 10 (Phase 8+)
jax           = ["jax", "flax", "optax", "keras"]
gcp           = ["google-genai", "google-cloud-aiplatform", "google-cloud-bigquery", "bigframes"]
dev           = ["jupyterlab", "nbmake", "pytest", "ruff"]

[tool.uv.sources]
torch = [{ index = "pytorch-cpu" }]
torchvision = [{ index = "pytorch-cpu" }]

[[tool.uv.index]]
name = "pytorch-cpu"
url = "https://download.pytorch.org/whl/cpu"
explicit = true
```

| Concern | Convention |
| :--- | :--- |
| **Kernel** | Select `learning/.venv` in VS Code, or run `uv run --group dev jupyter lab --ip 127.0.0.1 --port 8888 --no-browser` and open `http://localhost:8888` (auto-forwarded by VS Code Remote SSH) |
| **Install per folder** | `uv sync --group eda` (01), `--group deep-learning` (04–06), `--group tokenization` (07), `--group embeddings` (08), `--group rl` (09), `--group nlp` (10, together with `tokenization` and `embeddings`), `--group gcp` (☁️ notebooks), or `uv sync --all-groups` |
| **Reproducibility** | `learnkit.seed_everything(42)` at the top of every notebook; exact versions from `uv.lock` |
| **Speed** | `FAST_MODE = os.getenv("FAST_MODE", "1") == "1"` subsamples data and epochs; the header prints the expected CPU time |
| **Data and models** | Downloaded once to `learning/.cache/` (git-ignored); Hugging Face and dataset caches point there |
| **Plots** | Inline in notebooks; any `.py` script uses `matplotlib.use("Agg")` (repo rule `04`) |
| **Secrets** | `.env` (git-ignored) created from the committed `.env.example`; Application Default Credentials for GCP; `HF_TOKEN` only for gated models such as Gemma |
| **Committed outputs** | Executed notebooks are committed with outputs so they read well on GitHub — ≤ 2 MB each, widget state stripped |
| **Cloud cost guards** | BigQuery `maximum_bytes_billed`, sampled tables, explicit cleanup cells that delete every resource the notebook created |
| **Local servers** | Any UI or API binds to `127.0.0.1` on ports 8000–8999 and prints the `http://localhost:<port>` URL |


**LLM calls in core notebooks** go through `learnkit.llm()`, which can target a small local model (Hugging Face / Ollama) or the Gemini API depending on `.env`. Responses are cached to disk, and a small **recorded-responses fixture** is committed so notebooks also run offline and in CI.

---

## 5. Core Folders 01 to 09

Each folder lists its core question, why it matters for AI engineering, learning outcomes, the notebook sequence (the step-by-step build plus the break/play lab of each notebook), a mini-project, and its grounding. Notebook numbering restarts inside each folder. **⚡** in the `#` column marks the folder's three express notebooks ([The express path](#the-express-path)); **☁️** after a filename marks the optional Google Cloud notebook.

### Folder 01: Exploratory Data Analysis

> **Core question:** *What is really in this data — and can I trust it enough to train on it, evaluate with it, or put it in front of an LLM?*

**Why an AI engineer cares**

- **Data bounds model quality.** FineWeb filtered roughly 36T GPT-2 tokens of Common Crawl text down to 15T, and its educational subset (FineWeb-Edu, 1.3T tokens) matched other open datasets on MMLU with about 10× fewer tokens — curation beats volume (Tier 1, *Building LLMs*).
- In LLM systems, "EDA" applies to **eval sets, RAG corpora, prompt/trace logs and fine-tuning data**; duplicates, leakage and junk in any of them silently corrupt results.
- EDA findings become **data contracts** that protect production pipelines from drift.

**You will be able to**

1. Run a repeatable EDA checklist (schema, missingness, distributions, cardinality, duplicates, target, leakage).
2. Justify transformations (log, Box-Cox / Yeo-Johnson, quantile) and outlier-robust scaling.
3. Distinguish MCAR / MAR / MNAR missingness and impute without leakage.
4. Detect target leakage, time leakage and Simpson's paradox.
5. Profile text and LLM datasets (token lengths, duplicates, language, PII, quality outliers).
6. Encode findings as executable checks that fail loudly on drift.

| # | Notebook | 🛠️ Step-by-step build | 💥 Break / 🎛️ Play | Key APIs |
| :---: | :--- | :--- | :--- | :--- |
| 1 ⚡ | `01_first_look_and_eda_checklist.ipynb` | Load Ames Housing (`fetch_openml(data_id=42165, as_frame=True)`); write a 12-point `eda_checklist(df)` from scratch (dtypes, missing %, cardinality, constant/duplicate columns, numeric summaries, target skew); compare it with `skrub.TableReport` | 🎛️ Run the checklist on Ames, Titanic and Adult. 💥 Silently corrupt a column (unit change, `-999` sentinels, swapped columns) — does your checklist catch it? | `pandas`, `fetch_openml`, `skrub.TableReport` |
| 2 | `02_distributions_outliers_and_transformations.ipynb` | Histograms, ECDFs and QQ-plots by hand; z-score, IQR and MAD outlier rules; implement `log1p`, Box-Cox and Yeo-Johnson, then verify against `PowerTransformer` and `QuantileTransformer` | 🎛️ Skew/outlier sliders vs mean, median and std. 💥 `StandardScaler` vs `RobustScaler` with injected outliers | `PowerTransformer`, `QuantileTransformer`, `RobustScaler`, `FunctionTransformer` |
| 3 ⚡ | `03_missingness_and_data_quality.ipynb` | Simulate MCAR, MAR and MNAR on California Housing; missingness heatmaps; mean/median/kNN imputation by hand → `SimpleImputer`, `KNNImputer`, `IterativeImputer`, `MissingIndicator` inside a `Pipeline` | 💥 Impute *before* splitting and measure the leakage-inflated score vs the correct pipeline | `SimpleImputer(add_indicator=True)`, `KNNImputer`, `IterativeImputer`, `MissingIndicator` |
| 4 | `04_relationships_correlation_and_leakage.ipynb` | Pearson vs Spearman vs mutual information from scratch on nonlinear synthetic data; Cramér's V for categoricals; Simpson's paradox; a Titanic leakage hunt (`boat` and `body` encode survival) | 🎛️ Correlation explorer on "same statistics, different shapes" datasets. 💥 Target leakage → a "too good to be true" AUC; random splits on time-ordered data | `mutual_info_classif`, `mutual_info_regression`, `f_classif`, `TimeSeriesSplit` |
| 5 ⚡ | `05_eda_for_text_and_llm_datasets.ipynb` | 20 Newsgroups + a small instruction dataset: length distributions in characters, words and **tokens**; Zipf and Heaps plots; language ID; exact and **MinHash** near-duplicates; regex PII scan; tokens-per-character quality outliers (the GneissWeb / FineWeb-style filter) | 💥 Duplicated eval prompts leaking into training data → a contaminated benchmark score; HTML boilerplate inflating token counts | `fetch_20newsgroups`, `tiktoken`, `datasketch.MinHash` |
| 6 | `06_from_eda_to_data_contracts.ipynb` | Turn findings into executable checks: schema, ranges, null budgets, uniqueness, allowed categories, distribution drift (PSI, KS test) with readable failure reports | 💥 Feed a drifted "next month" batch and watch the contract fail loudly | `pandera` (or plain `assert`s), `scipy.stats.ks_2samp` |
| 7 | `07_scale_on_gcp_bigquery_eda.ipynb` ☁️ | Re-run the checklist on a BigQuery public dataset with BigQuery DataFrames (`bpd.read_gbq`, `describe`, `value_counts`, `.plot.hist`; note `extra_query_labels` apply to DataFrame ops, not raw `%%bqsql` / `read_gbq(SQL)`); `ML.DESCRIBE_DATA` (`top_values` via `top_k`); data insights and data canvas; `AI.KEY_DRIVERS` / contribution analysis; `AI.CLASSIFY` and `AI.GENERATE` to explore free-text columns | 💥 A query-cost explosion → fix it with `maximum_bytes_billed`, column pruning and sampling | `bigframes.pandas`, `ML.DESCRIBE_DATA`, `AI.KEY_DRIVERS`, `AI.CLASSIFY` |

**🎯 Mini-project — "EDA → Data Contract":** pick a messy public dataset and deliver an EDA report, an executable contract and a one-page *data card* (source, collection process, known biases, intended use).

**Grounding:** Tier 1 `Scikit-Learn: Preprocessing, Pipelines & Metrics` — doc examples *Compare the effect of different scalers on data with outliers*, *Map data to a normal distribution*, *Imputing missing values before building an estimator* and *Comparison of F-test and mutual information*. Tier 1 `BigQuery Docs — P1` — BigQuery DataFrames, `ML.DESCRIBE_DATA`, `AI.KEY_DRIVERS`, contribution analysis, data insights, Colab Enterprise Data Science Agent. Tier 1 `Building LLMs` — FineWeb filtering and MinHash deduplication. Tier 2 — skrub `TableReport` and pandera documentation.

**Go deeper:** [`workshops/machine-learning/`](../workshops/machine-learning/) (module 01), [`demos/da-unstructured-insights/`](../demos/da-unstructured-insights/), [`workshops/bigquery-ai-ml-bigframes/`](../workshops/bigquery-ai-ml-bigframes/).

---

### Folder 02: Supervised Learning

> **Core question:** *How does a model learn a mapping from inputs to labeled outputs — and how do I know it will still work on tomorrow's data?*

**Why an AI engineer cares**

- Classic supervised models are the **cheapest, fastest "AI" in production**: routers, intent classifiers, guardrail classifiers, rerankers and LLM-output validators often cost orders of magnitude less per request than an LLM call.
- **Reward models and LLM judges are supervised learners**; calibration, thresholds and train/validation/test discipline are exactly how LLM systems are evaluated.
- Temperature scaling for calibration is the same idea as LLM sampling temperature — logits divided by a scalar.

**You will be able to**

1. Implement kNN, linear/logistic regression, CART and gradient boosting from scratch.
2. Choose metrics and decision thresholds that reflect business costs, and calibrate probabilities.
3. Run leakage-free model selection with cross-validation, baselines and confidence intervals.
4. Decide when a classic classifier beats (or should front) an LLM.

| # | Notebook | 🛠️ Step-by-step build | 💥 Break / 🎛️ Play | Key APIs |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `01_knn_from_scratch.ipynb` | Vectorized distances in NumPy, majority vote, decision-boundary plots; verify against `KNeighborsClassifier`; the curse of dimensionality (distance concentration as dimensions grow) | 🎛️ `k` slider → watch over- and under-fitting boundaries. 💥 Unscaled features (income vs age) wreck kNN | `KNeighborsClassifier`, `DecisionBoundaryDisplay`, `StandardScaler` |
| 2 ⚡ | `02_linear_and_logistic_regression_from_scratch.ipynb` | Normal equation → ridge/lasso → sigmoid + log-loss → softmax; verify against `LinearRegression`, `Ridge`, `Lasso`, `LogisticRegression`; GLMs for counts (*Poisson regression and non-normal loss*) | 🎛️ Regularization paths (*Ridge coefficients as a function of the L2 regularization*). 💥 Multicollinearity → exploding coefficients; perfectly separable data → logistic weights diverge without regularization | `LinearRegression`, `Ridge`, `Lasso`, `LogisticRegression` (use `C` / `l1_ratio`; `penalty` is deprecated since 1.8), `PoissonRegressor` |
| 3 | `03_trees_forests_and_boosting.ipynb` | Decision stump → recursive CART with Gini/entropy → bagging → random forest → gradient boosting on residuals in ~30 lines; verify against `DecisionTreeClassifier`, `RandomForestClassifier` and `HistGradientBoostingClassifier(categorical_features="from_dtype", early_stopping=True)` with native NaN support and validation-set early stopping (`fit(X, y, X_val=..., y_val=...)`, new in 1.7; note `early_stopping="auto"` stays off at ≤ 10k rows and ignores `X_val`); inspect the models with impurity importances **paired with `permutation_importance` on the held-out set** and `PartialDependenceDisplay` | 🎛️ Animate boosting rounds shrinking residuals. 💥 A deep single tree memorizes noise (*Single estimator versus bagging: bias-variance decomposition*); fix it with ensembles and `monotonic_cst`. 💥 A random high-cardinality ID column ranks high in impurity importance but near zero in held-out permutation importance (*Permutation Importance vs Random Forest Feature Importance (MDI)*) | `DecisionTreeClassifier`, `RandomForestClassifier`, `HistGradientBoostingClassifier`, `ExtraTreesClassifier` (NaN support since 1.6), `permutation_importance`, `PartialDependenceDisplay` |
| 4 | `04_metrics_thresholds_and_calibration.ipynb` | Confusion matrix, precision/recall/F1, ROC and PR curves from scratch; cost-sensitive threshold selection; reliability diagrams; temperature scaling by hand → `CalibratedClassifierCV(method="temperature")` (1.8; temperature `T = 1/(2·beta_)` binary, `1/beta_` multiclass) | 🎛️ Threshold slider vs business cost. 💥 99% accuracy on 1%-positive fraud data; over-confident boosted probabilities | `TunedThresholdClassifierCV`, `FixedThresholdClassifier`, `metric_at_thresholds` (`(values, thresholds)`, 1.9), `confusion_matrix_at_thresholds` (`(tns, fps, fns, tps, thresholds)`, 1.9), `PrecisionRecallDisplay.from_cv_results` (1.9), `CalibrationDisplay` |
| 5 ⚡ | `05_generalization_cv_and_model_selection.ipynb` | Bias-variance simulation (polynomial fits on resampled data); k-fold, stratified, group and time-series splits by hand → `cross_validate`; naive + simple baselines; bootstrap 95% CIs; slice-based error analysis; leakage-free `Pipeline` + `ColumnTransformer` with `.set_output(transform="pandas")` (`TargetEncoder(cv=...)`); `sklearn.callback` (`ScoringMonitor` attached to the estimator step; `LogisticRegression` callbacks with `lbfgs` only; experimental in 1.9) | 🎛️ `LearningCurveDisplay` / `ValidationCurveDisplay`. 💥 Tuning on the test set; the same user in train and test (group leakage) | `cross_validate`, `GroupKFold`, `GridSearchCV`, `HalvingRandomSearchCV`, `RocCurveDisplay.from_cv_results` |
| 6 ⚡ | `06_supervised_learning_for_ai_engineers.ipynb` | Build a **support-ticket router**: TF-IDF + logistic regression vs zero-shot LLM classification (via `learnkit.llm()`); compare accuracy, p95 latency and cost per 1k requests; a **cascade** that escalates only low-confidence tickets to the LLM; the same recipe as an **LLM-tier router** that predicts prompt difficulty and sends each prompt to a small, medium or large model (tiers configured in `.env`), with a p95 routing-latency target that is measured, not assumed; a tiny "LLM-answer quality" classifier as a preview of reward models (09) and judges (14) | 💥 Distribution shift (new product names) → confidence drops → fallback triggers | `TfidfVectorizer`, `LogisticRegression`, `predict_proba`, `learnkit.meters` |
| 7 | `07_scale_on_gcp_bigquery_ml.ipynb` ☁️ | `bigquery-public-data.ml_datasets.census_adult_income` with `LOGISTIC_REG` and `BOOSTED_TREE_CLASSIFIER`; a `TRANSFORM` clause (`ML.STANDARD_SCALER`, `ML.QUANTILE_BUCKETIZE`, `ML.FEATURE_CROSS`); `ML.EVALUATE`, `ML.PREDICT`, `ML.EXPLAIN_PREDICT`, `ML.GLOBAL_EXPLAIN`; `NUM_TRIALS` hyperparameter tuning; the same model with `bigframes.ml`; `AI.CLASSIFY` (LLM) vs the trained model on a text label | 💥 Forgetting `TRANSFORM` → training/serving skew | `CREATE MODEL`, `ML.EVALUATE`, `ML.EXPLAIN_PREDICT`, `bigframes.ml`, `AI.CLASSIFY` |

**🎯 Mini-project — "Ticket triage router":** a classic model first, an LLM fallback for low-confidence tickets, and a cost-versus-quality curve that justifies the escalation threshold.

**Grounding:** Tier 1 `Scikit-Learn: Supervised Learning & Examples` — the Display classes and gallery examples named above, plus *Comparing Random Forests and Histogram Gradient Boosting models*. Tier 1 `Scikit-Learn: Release Notes` — `TunedThresholdClassifierCV` / `FixedThresholdClassifier` (1.5), `FrozenEstimator` (1.6), HGB `X_val`/`y_val` and `from_cv_results` displays (1.7), temperature calibration and the `penalty` deprecation (1.8), `sklearn.callback` and `metric_at_thresholds` (1.9). Tier 1 `BigQuery Docs — P1` — BQML model types, `TRANSFORM`, explainability functions, `NUM_TRIALS`, `AI.CLASSIFY`. Tier 2 — the scikit-learn inspection guides (permutation importance and partial dependence).

**Go deeper:** [`workshops/machine-learning/`](../workshops/machine-learning/) (modules 02–05), [`demos/adk-model-routing/`](../demos/adk-model-routing/), [`workshops/bigquery-ai-ml-bigframes/`](../workshops/bigquery-ai-ml-bigframes/).

---

### Folder 03: Unsupervised Learning

> **Core question:** *What structure exists in data when nobody gave us labels — and how do we use it?*

**Why an AI engineer cares**

- **Intent and topic discovery** from chat logs and feedback is how new routes, tools and eval categories are found.
- **Deduplication, anomaly and out-of-distribution (OOD) detection** keep RAG corpora clean and power input guardrails.
- **Clustering failures** is how agent evaluation scales: Agent Platform's evaluation tooling groups failed cases into *loss clusters* (Tier 1, Agent Platform P1).
- PCA and friends compress embeddings and make high-dimensional data visible.

**You will be able to**

1. Implement k-means (with k-means++), DBSCAN, Gaussian-mixture EM and PCA from scratch.
2. Pick a clustering family from the data's geometry and evaluate it with and without labels.
3. Use dimensionality reduction honestly (and know what t-SNE/UMAP plots cannot tell you).
4. Build OOD detectors, near-duplicate filters and topic pipelines for text.

| # | Notebook | 🛠️ Step-by-step build | 💥 Break / 🎛️ Play | Key APIs |
| :---: | :--- | :--- | :--- | :--- |
| 1 ⚡ | `01_kmeans_from_scratch.ipynb` | Lloyd's algorithm in NumPy, k-means++ initialization, inertia/elbow and silhouette from scratch; verify against `KMeans`; scale up with `MiniBatchKMeans` and `BisectingKMeans` | 🎛️ Step-through animation of assignment/update steps. 💥 Anisotropic and unequal-variance blobs (*Demonstration of k-means assumptions*); bad initialization → local minima | `KMeans`, `MiniBatchKMeans`, `BisectingKMeans`, `silhouette_score` |
| 2 | `02_density_hierarchical_and_probabilistic_clustering.ipynb` | DBSCAN core/border/noise points from scratch → `DBSCAN`, `HDBSCAN`, `OPTICS`; agglomerative linkage comparison and dendrograms; 1-D then 2-D Gaussian-mixture EM by hand → `GaussianMixture` and `BayesianGaussianMixture` | 🎛️ *Comparing different clustering algorithms on toy datasets*. 💥 ε too small/large; label-free scores that reward the wrong clustering; *Adjustment for chance in clustering performance evaluation* | `DBSCAN`, `HDBSCAN`, `OPTICS`, `AgglomerativeClustering`, `GaussianMixture`, `adjusted_rand_score` |
| 3 ⚡ | `03_dimensionality_reduction_pca_tsne_umap.ipynb` | PCA via covariance eigendecomposition and via SVD from scratch; explained variance; eigenfaces on Olivetti faces; `IncrementalPCA` and `KernelPCA`; t-SNE and UMAP on digits | 🎛️ Reconstruct faces with a "number of components" slider. 💥 Reading cluster sizes and distances off a t-SNE plot; PCA without scaling | `PCA`, `IncrementalPCA`, `KernelPCA`, `TSNE`, `umap.UMAP` |
| 4 | `04_anomaly_and_novelty_detection.ipynb` | z-score and Mahalanobis distance from scratch; build one isolation tree by hand → `IsolationForest`; `LocalOutlierFactor(novelty=True)`, `OneClassSVM`, `EllipticEnvelope`; evaluate with PR-AUC | 💥 Mis-set `contamination`; outlier vs novelty detection confusion; an OOD-prompt detector based on embedding distance to training centroids | `IsolationForest`, `LocalOutlierFactor`, `OneClassSVM`, `EllipticEnvelope` |
| 5 | `05_topic_discovery_on_text.ipynb` | 20 Newsgroups: `TfidfVectorizer` + `NMF` / `LatentDirichletAllocation` vs a from-scratch "embed → UMAP → HDBSCAN → class-based TF-IDF keywords" pipeline; *Clustering text documents using k-means* | 💥 Boilerplate and stop words dominating topics; hundreds of micro-clusters | `NMF`, `LatentDirichletAllocation`, `HDBSCAN`, `sentence-transformers` |
| 6 ⚡ | `06_unsupervised_learning_for_ai_engineers.ipynb` | (a) intent discovery on a synthetic support-chat log; (b) MinHash LSH near-duplicate removal for a RAG corpus; (c) a semantic cache with a cosine-similarity threshold; (d) clustering LLM eval failures into error modes | 💥 Semantic-cache threshold too loose → wrong cached answers served; measure hit rate vs error rate | `datasketch.MinHashLSH`, `HDBSCAN`, `learnkit.llm()` |
| 7 | `07_scale_on_gcp_bigquery_ml_unsupervised.ipynb` ☁️ | BQML `KMEANS` on `ml_datasets.penguins` + `ML.CENTROIDS`; `KMEANS` with `DISTANCE_TYPE = 'COSINE'` over `AI.GENERATE_EMBEDDING` vectors of `bbc_news.fulltext`; `PCA` + `ML.PRINCIPAL_COMPONENTS`; `AUTOENCODER` + `ML.DETECT_ANOMALIES` (`contamination`) on `ml_datasets.ulb_fraud_detection`; optional Spark MLlib on Dataproc Serverless | 💥 Clustering raw (unnormalized) embeddings with Euclidean distance | `CREATE MODEL ... KMEANS`, `ML.CENTROIDS`, `ML.PRINCIPAL_COMPONENTS`, `ML.DETECT_ANOMALIES` |

**🎯 Mini-project — "Intent discovery from chat logs":** cluster unlabeled conversations → have an LLM name each cluster → train a supervised router on the named clusters (closing the loop with Folder 02).

**Grounding:** Tier 1 `Scikit-Learn: Unsupervised Learning & Decomposition` — gallery examples named above plus *A demo of K-Means clustering on the handwritten digits data*, *Comparison of the K-Means and MiniBatchKMeans clustering algorithms*, *Demo of HDBSCAN clustering algorithm*, *Kernel PCA* and *Incremental PCA*. Tier 1 `BigQuery Docs — P1` — `KMEANS`, `PCA`, `AUTOENCODER`, `ML.DETECT_ANOMALIES`, `MATRIX_FACTORIZATION`, embedding clustering. Tier 1 `Gemini Enterprise Agent Platform — P1` — loss clusters for failed evaluations.

**Go deeper:** [`workshops/machine-learning/`](../workshops/machine-learning/) (unsupervised module), [`workshops/apache-spark-ml/`](../workshops/apache-spark-ml/) (clustering at scale).

---

### Folder 04: Gradient Descent and Optimization

> **Core question:** *How does a model actually learn — how do we find parameters that minimize a loss, quickly and stably?*

**Why an AI engineer cares**

- Every neural network, LLM fine-tune and LoRA adapter is trained with a gradient-descent variant; **reading loss curves, spotting divergence and choosing learning rate, batch size and schedule** are everyday fine-tuning skills.
- **Optimizer state costs memory.** In mixed-precision AdamW training each parameter costs about 16 bytes (2 B bf16 weights + 2 B gradients + 4 B fp32 master weights + 8 B for Adam's two moments), or 20 bytes with fp32 gradient accumulation (Tier 1, Ultra-Scale Playbook) — which is why training needs far more memory than inference.
- Modern LLM recipes combine **warmup**, **cosine or warmup-stable-decay (WSD)** schedules, **gradient clipping** (typically max-norm 1.0), **bf16**, **gradient accumulation** (global batch = micro-batch × accumulation steps × data-parallel ranks) and newer optimizers such as **Muon**.

**You will be able to**

1. Derive and implement gradient descent for linear and logistic regression and explain learning-rate stability.
2. Build a reverse-mode autodiff engine and verify it against PyTorch and JAX.
3. Implement and compare SGD, momentum, Nesterov, AdaGrad, RMSProp, Adam, AdamW and Muon.
4. Design LR schedules and batch/accumulation settings, and debug broken training runs.

| # | Notebook | 🛠️ Step-by-step build | 💥 Break / 🎛️ Play | Key APIs |
| :---: | :--- | :--- | :--- | :--- |
| 1 ⚡ | `01_derivatives_and_downhill_intuition.ipynb` | Finite-difference vs analytic derivatives; 1-D and 2-D gradient descent on quadratic bowls; condition number and zig-zagging; a reusable gradient-checking utility | 🎛️ Contour plot with a learning-rate slider and a live trajectory. 💥 Learning rate above `2/λ_max` → oscillation, then divergence | `numpy`, `matplotlib.animation` |
| 2 | `02_gd_for_linear_and_logistic_regression.ipynb` | Batch, mini-batch and stochastic GD from scratch, compared with the closed form; the effect of feature scaling; then `SGDRegressor` / `SGDClassifier` (`learning_rate` = `constant` / `optimal` / `invscaling` / `adaptive`, `eta0`, `power_t`, `average`, `early_stopping`, `partial_fit` for out-of-core streams) and the `LogisticRegression` solver matrix (`lbfgs`, `newton-cg`, `newton-cholesky`, `sag`, `saga`, `liblinear`) | 💥 Unscaled features with `sag` / `saga` → `ConvergenceWarning`; watch convergence live with `sklearn.callback` (1.9) | `SGDClassifier`, `SGDRegressor`, `LogisticRegression(solver=...)`, `partial_fit` |
| 3 | `03_autograd_from_scratch.ipynb` | A micrograd-style scalar `Value` with reverse-mode autodiff (computational graph, topological sort, chain rule) → a vectorized tensor version → train a tiny MLP; verify gradients against `torch.autograd` and `jax.grad` | 🎛️ Render the computational graph. 💥 Forgetting `zero_grad()` (gradients accumulate), in-place ops breaking autograd, `.detach()` silently zeroing gradients | `torch.autograd`, `jax.grad` |
| 4 | `04_optimizer_zoo.ipynb` | SGD, momentum, Nesterov, AdaGrad, RMSProp, Adam, AdamW (decoupled weight decay) and **Muon** (momentum + Newton–Schulz orthogonalization for 2-D hidden weights, with AdamW kept for embeddings, norms and the head) from scratch; race them on Rosenbrock, Beale, a saddle point and a small MLP; verify against `torch.optim`; optimizer-memory accounting per parameter | 🎛️ Optimizer race animation. 💥 Adam + L2 penalty vs AdamW; tiny `eps`; `β₂` too low → instability | `torch.optim.SGD`, `Adam`, `AdamW`, `Muon` (PyTorch ≥ 2.9) |
| 5 ⚡ | `05_lr_schedules_batch_size_and_stability.ipynb` | Constant, step, warmup + cosine and **WSD** schedules (long constant phase, short final decay — lets you extend a run mid-way); LR range test; batch size vs gradient noise and the critical batch size; gradient accumulation; global batch size in tokens; gradient clipping; fp32 vs bf16 vs fp16 + loss scaling; train the same char model under each schedule | 💥 No warmup → early loss spike; clipping off → loss spikes; fp16 without loss scaling → underflow | `torch.optim.lr_scheduler`, `torch.nn.utils.clip_grad_norm_`, `torch.autocast` |
| 6 ⚡ | `06_debugging_training_runs.ipynb` | "Eight seeded bugs" lab: wrong loss reduction, shuffled labels, LR × 100, missing `model.train()` / `model.eval()`, softmax over the wrong axis, data leakage, exploding gradients, dead ReLUs; diagnostics: overfit-one-batch test, gradient-norm and update-to-weight ratio plots, a "loss-curve zoo" | 💥 The whole notebook is a break-it lab: learners match mystery loss curves to their bugs | `torch`, `learnkit.plots` |
| 7 | `07_scale_on_gcp_optimization.ipynb` ☁️ | BQML `LINEAR_REG` / `LOGISTIC_REG` optimizer options — `OPTIMIZE_STRATEGY` (`AUTO_STRATEGY`, `BATCH_GRADIENT_DESCENT`, `NORMAL_EQUATION`), `LEARN_RATE_STRATEGY` (`LINE_SEARCH` default, `CONSTANT`), `LEARN_RATE`, `LS_INIT_LEARN_RATE`, `MAX_ITERATIONS`, `EARLY_STOP`, `MIN_REL_PROGRESS`, `L1_REG`, `L2_REG`; plot `ML.TRAINING_INFO` (iteration, loss, eval loss, learning rate, duration) against your from-scratch curves; then a Vizier hyperparameter-tuning job (Bayesian optimization) over LR, batch size and warmup for the notebook-05 PyTorch script | 💥 A `CONSTANT` learning rate that is too high → oscillating loss in `ML.TRAINING_INFO` | `CREATE MODEL ... OPTIONS(...)`, `ML.TRAINING_INFO`, `aiplatform.HyperparameterTuningJob` |

**🎯 Mini-project — "Optimizer bake-off":** train the same tiny model with 4 optimizers × 3 schedules × 3 seeds; report mean ± 95% CI of final validation loss and wall-clock time; recommend a default with evidence.

**Grounding:** Tier 1 `Scikit-Learn: Supervised Learning & Examples` — `SGD*` learning-rate schedules, `partial_fit`, MLP solvers (`adam`, `sgd` with momentum/Nesterov, `lbfgs`), `LogisticRegression` solvers and scaling tips; *Compare Stochastic learning strategies for MLPClassifier*. Tier 1 `Building LLMs` — bytes-per-parameter rules, warmup, cosine vs WSD, clipping, global-batch formula, bf16 vs fp16 loss scaling, FP8 (`e4m3` forward / `e5m2` backward). Tier 1 `BigQuery Docs — P1` — BQML optimizer options and `ML.TRAINING_INFO`. Tier 1 `Gemini Enterprise Agent Platform — P1` — hyperparameter tuning with Vizier. Tier 2 — micrograd, PyTorch `torch.optim` docs (Muon added in 2.9), Muon write-ups.

**Go deeper:** [`workshops/machine-learning/`](../workshops/machine-learning/), [`workshops/agent-platform-mlops/`](../workshops/agent-platform-mlops/) (hyperparameter tuning).

---

### Folder 05: Deep Learning

> **Core question:** *How do stacks of differentiable layers learn useful representations — and how do I turn a notebook experiment into a model artifact someone else can run?*

**Why an AI engineer cares**

- Every foundation model is a deep network. Initialization, normalization, residual connections and regularization explain why training runs succeed or diverge — and why aggressive fine-tuning makes models forget what they knew.
- **Representations are reusable.** A CNN's penultimate layer, an autoencoder's bottleneck and an LLM's hidden states are all embeddings (Folder 08); a frozen pretrained encoder plus a small trained head is often the cheapest custom model you can ship.
- **A notebook is not a model.** Resumable checkpoints, experiment tracking, an exported graph with measured p50/p95 latency and a model card are what make a model reproducible, deployable and reviewable.
- scikit-learn's own docs warn that its MLP implementation "is not intended for large-scale applications" and offers no GPU support (Tier 1) — the reason this folder moves to PyTorch.

**You will be able to**

1. Implement the forward and backward passes of an MLP by hand.
2. Write idiomatic PyTorch training loops (and read the same model in Keras 3 or Flax NNX).
3. Train deep networks stably (initialization, normalization, residuals, regularization).
4. Build convolutions and autoencoders (including a VAE), and reuse pretrained networks with transfer learning.
5. Package a trained model as a resumable, exported, benchmarked and documented artifact.

| # | Notebook | 🛠️ Step-by-step build | 💥 Break / 🎛️ Play | Key APIs |
| :---: | :--- | :--- | :--- | :--- |
| 1 ⚡ | `01_neural_network_from_scratch_numpy.ipynb` | Perceptron → 2-layer MLP with manual backprop (matrix calculus; the softmax + cross-entropy gradient derived step by step) on spirals and moons; verify against finite differences, `torch.autograd` and `MLPClassifier` | 🎛️ A "playground" widget (hidden units, activation, learning rate, `alpha`). 💥 Sigmoid saturation → vanishing gradients; all-zero initialization → symmetric neurons | `numpy`, `MLPClassifier` |
| 2 ⚡ | `02_pytorch_fundamentals.ipynb` | Tensors and broadcasting, autograd, `nn.Module`, `Dataset` / `DataLoader`, a clean train/eval loop, checkpoints with `state_dict` + safetensors, optional `torch.compile`; port the NumPy MLP (re-created in one cell); sidebar: the same model in Keras 3 and Flax NNX (`nnx.Module`, `nnx.Optimizer`, `nnx.value_and_grad`, `nnx.jit`) | 💥 dtype/device mismatches; forgetting `model.eval()` and `torch.no_grad()` at inference | `torch.nn`, `torch.utils.data`, `safetensors.torch` |
| 3 | `03_training_deep_networks.ipynb` | Xavier/He initialization, BatchNorm vs LayerNorm vs RMSNorm, residual connections, dropout, weight decay and augmentation on FashionMNIST; per-layer activation and gradient histograms | 💥 A 20-layer plain MLP whose gradients vanish → fix it with residuals + normalization and watch the histograms recover | `nn.LayerNorm`, `nn.RMSNorm`, `nn.init` |
| 4 | `04_cnns_and_transfer_learning.ipynb` | 2-D convolution from scratch (loops → im2col) → `nn.Conv2d`; a small CNN on FashionMNIST or a CIFAR-10 subset; transfer learning with a pretrained torchvision ResNet-18 or MobileNetV3 (frozen features vs full fine-tuning) on a tiny dataset; saliency maps | 💥 Full fine-tuning with a high learning rate destroys pretrained features (catastrophic forgetting) — the motivation for LoRA in Folder 15 | `nn.Conv2d`, `torchvision.models` |
| 5 | `05_autoencoders_and_representation_learning.ipynb` | An autoencoder on FashionMNIST (encoder → bottleneck → decoder) → a denoising autoencoder → reconstruction error as an anomaly score (compared with Folder 03's `IsolationForest`) → a **variational autoencoder**: the reparameterization trick and the ELBO (reconstruction term − KL term) derived step by step; sampling and latent-space interpolation; how VAEs lead to latent diffusion (a bridge to Folder 20) | 🎛️ Sliders that decode any point of a 2-D latent space. 💥 KL weight too high → **posterior collapse** (the decoder ignores the latent code); a bottleneck as wide as the input → a useless identity map | `torch.nn`, `torch.distributions.Normal`, `torch.distributions.kl_divergence` |
| 6 ⚡ | `06_from_notebook_to_model_artifact.ipynb` | Start from a compact FashionMNIST CNN trainer (rebuilt in one cell, so the notebook runs standalone) and refactor it into a config-driven module with a small CLI; checkpoint and resume (model, optimizer, scheduler and RNG state); early stopping; TensorBoard logging with `SummaryWriter`; export with `torch.onnx.export(..., dynamo=True)` (built on `torch.export`) → run the graph in ONNX Runtime with a numerical-parity check against PyTorch and p50/p95 CPU latency per batch size; write a model card | 💥 Resume without the optimizer state → a loss spike; export with a fixed batch dimension → batch-size-8 requests fail → re-export with `dynamic_shapes` | `torch.export`, `torch.onnx.export`, `onnxruntime.InferenceSession`, `torch.utils.tensorboard.SummaryWriter` |
| 7 | `07_scale_on_gcp_custom_training.ipynb` ☁️ | Run the notebook-06 trainer as an Agent Platform (Vertex AI) `CustomJob` on one GPU with a prebuilt PyTorch training container (`CustomJob.from_local_script`); track runs in Agent Platform Experiments and managed TensorBoard (`AIP_TENSORBOARD_LOG_DIR`); register the model with `aiplatform.Model.upload` and a prebuilt prediction container (importing into Model Registry is not billed — charges start when you deploy or run batch prediction); `model.batch_predict` or a short-lived endpoint (`Endpoint.create`, `model.deploy`, `endpoint.predict`); a cleanup cell with `endpoint.undeploy_all()`, `endpoint.delete()` and `model.delete()` | 💥 Forget to undeploy → an idle endpoint keeps billing; the cleanup cell and a budget alert catch it | `aiplatform.CustomJob`, `aiplatform.Model.upload`, `Model.batch_predict`, `Endpoint.undeploy_all` |

**🎯 Mini-project — "Ship a small vision model":** train a FashionMNIST (or CIFAR-10-subset) classifier, export it to ONNX, report accuracy parity and p50/p95 CPU latency against the PyTorch original, and publish a model card (data, metrics, limitations, intended use).

**Grounding:** Tier 1 `Scikit-Learn: Supervised Learning & Examples` — `MLPClassifier` / `MLPRegressor` / `BernoulliRBM` and the large-scale warning. Tier 1 `Gemini Enterprise Agent Platform — P1` — CustomJob, prebuilt training and prediction containers, Experiments and managed TensorBoard, Model Registry import (`Model.upload`), online endpoints, batch prediction, undeploy and cleanup. Tier 2 — PyTorch (`torch.export`, `torch.onnx`, TensorBoard), ONNX Runtime, Flax NNX and Keras 3 documentation; the VAE paper; Karpathy's *Neural Networks: Zero to Hero* and makemore.

**Go deeper:** [`workshops/agent-platform-mlops/`](../workshops/agent-platform-mlops/) (custom training, Model Registry and serving on Agent Platform).

---

### Folder 06: Attention and Transformers

> **Core question:** *How does attention let every token look at every other token — and how do stacked transformer blocks become a language model you can train on a laptop?*

**Why an AI engineer cares**

- Every LLM you call is a transformer. Attention, the **KV cache**, positional encodings and normalization explain **latency, memory, context-length cost and long-context quality**.
- **Attention is quadratic in sequence length.** Per layer it costs about `4·B·s²·h` FLOPs, and a naive implementation stores an `s × s` score matrix per head; FlashAttention tiles the computation through fast on-chip SRAM with an online softmax, so memory grows only linearly with `s` (Tier 1, *Building LLMs*).
- **The KV cache drives serving cost.** In bf16 it holds `2 × 2 × L × b × s × n_kv × d_head` bytes (K and V at 2 bytes each). That is why GQA exists (Llama 3 8B shares 8 KV heads across 32 query heads), why DeepSeek-V3 compresses the cache with multi-head latent attention (MLA), and why the tensor-parallel degree is usually capped at the number of KV heads (Tier 1).
- **Napkin math you will use weekly:** parameters ≈ `12·L·h²` (+ `V·h` for embeddings), training FLOPs ≈ `6·N·D`, training memory ≈ 16–20 bytes/parameter + activations (Tier 1, Ultra-Scale Playbook) — enough to tell whether a fine-tune fits on a GPU and roughly what it costs.
- **Mixture-of-Experts decouples total parameters from per-token compute.** Mixtral routes each token to 2 of 8 experts; DeepSeek-V3 activates 8 of 256 routed experts (671B total, 37B active parameters) — at the price of routing, load-balancing and all-to-all communication problems (Tier 1).

**You will be able to**

1. Derive scaled dot-product attention, causal and padding masks and multi-head attention, and verify them against PyTorch.
2. Implement sinusoidal, learned and rotary (RoPE) positions and assemble a pre-norm transformer block (RMSNorm, SwiGLU, residuals).
3. Train a tiny GPT on a CPU and sample from it.
4. Compare MHA, MQA, GQA and MLA, explain FlashAttention's online softmax, and read encoder, decoder and MoE model configurations.
5. Estimate parameters, memory, FLOPs, KV-cache size and cost before running anything.

| # | Notebook | 🛠️ Step-by-step build | 💥 Break / 🎛️ Play | Key APIs |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `01_from_sequences_to_attention.ipynb` | Why a fixed-size recurrent state bottlenecks long inputs (a tiny GRU on a copy task as sequences grow); attention as a soft dictionary lookup with queries, keys and values; scaled dot-product attention by hand in NumPy, one matrix at a time; attention weights as heatmaps | 🎛️ Move a query vector and watch the attention weights shift. 💥 Drop the `√d` scaling → the softmax saturates as `d` grows and gradients vanish | `numpy`, `torch.nn.GRU` |
| 2 ⚡ | `02_self_attention_masks_and_multi_head.ipynb` | Self-attention in PyTorch; causal and padding masks; multi-head attention through reshapes (split heads → attend → merge → output projection); parity with `F.scaled_dot_product_attention` and `nn.MultiheadAttention` | 🎛️ Per-head attention heatmaps; the Transformer Explainer. 💥 No causal mask → perfect training loss, garbage generation; no padding mask → outputs change with the amount of padding in the batch | `F.scaled_dot_product_attention`, `nn.MultiheadAttention` |
| 3 | `03_positional_encodings_and_the_transformer_block.ipynb` | Sinusoidal vs learned positions vs **RoPE** (rotate query/key pairs by position-dependent angles; no extra parameters), with a property test that RoPE attention scores depend only on relative position; pre-norm vs post-norm; RMSNorm; a SwiGLU MLP (intermediate size ≈ `8/3·h`); the residual stream; assemble one block and count its parameters | 💥 Remove positional information → the block is permutation-equivariant ("dog bites man" looks like "man bites dog"); post-norm + a deep stack + a high learning rate → divergence | `nn.RMSNorm`, `F.silu` |
| 4 ⚡ | `04_build_a_tiny_gpt_on_cpu.ipynb` | Stack the notebook-03 blocks (rebuilt in one cell, so the notebook runs standalone) into a character-level GPT on Tiny Shakespeare (BPE comes later, in Folder 07): ~1–10M parameters, 10–20 min on CPU; train/validation curves; sampling with temperature and top-k; check the parameter-count formula against `sum(p.numel() for p in model.parameters())`; save with safetensors; compare your architecture with the 3-D LLM Visualization | 🎛️ Sample from different checkpoints and temperatures. 💥 Overfitting a tiny corpus; a context window too short to learn structure | `torch`, `safetensors` |
| 5 | `05_efficient_attention_variants.ipynb` | MHA vs MQA vs GQA vs MLA: KV-cache bytes per token for real model configurations; GQA through SDPA's `enable_gqa=True`, verified against MHA with repeated K/V heads; **online softmax** from scratch, verified against the standard softmax; FlashAttention-style tiled attention in NumPy, verified against full attention without ever materializing the `s × s` matrix; sliding-window attention; measured memory vs sequence length | 🎛️ A KV-cache calculator (model, context length, batch → GB). 💥 Naive attention runs out of memory at long context while the tiled version does not | `F.scaled_dot_product_attention(..., enable_gqa=True)`, `torch.nn.attention.sdpa_kernel` |
| 6 | `06_model_families_encoders_decoders_and_moe.ipynb` | Encoder-only (BERT-style, bidirectional) vs decoder-only (GPT-style, causal) vs encoder–decoder (T5-style): read real configurations with `AutoConfig` (config files only, no weights) and reproduce their parameter counts; a **Mixture-of-Experts** layer from scratch: top-k router, expert MLPs, the load-balancing auxiliary loss and expert capacity; total vs active parameters | 💥 Train the MoE without the auxiliary loss → **router collapse** (a few experts receive almost every token); compare expert-load histograms before and after | `transformers.AutoConfig`, `torch.topk` |
| 7 ⚡ | `07_memory_compute_and_scaling_laws.ipynb` | Calculators: parameters, training memory (16 bytes/param mixed-precision AdamW, 20 with fp32 gradient accumulation, activations ≈ `L·s·b·h·(34 + 5·a·s/h)` bytes without recomputation), FLOPs ≈ `6·N·D`, wall-clock = FLOPs / (peak × MFU); full vs selective activation recomputation (full costs ≈ 30–40% extra compute); **KV-cache serving memory** (`2 · L · n_kv · d_head · bytes` per token) and the maximum number of concurrent sequences a GPU can hold; tokens-per-parameter scaling laws and why small modern models are deliberately "over-trained" for cheap inference; measure the tiny GPT's CPU throughput (a freshly initialized model is enough, so the notebook runs standalone) and extrapolate | 💥 Predict whether a configuration — training or serving — will run out of memory *before* running it, then verify | `learnkit` calculators, `torch.profiler` |
| 8 | `08_scale_on_gcp_gpu_tpu_training.ipynb` ☁️ | Package the tiny-GPT trainer as a module → an Agent Platform (Vertex AI) `CustomJob` running multi-GPU DDP with `torchrun` and worker pools (optional Reduction Server), tracked in Experiments and managed TensorBoard (single-GPU basics are in 05/07) → FSDP once the model no longer fits on one GPU → optional JAX/Flax NNX on TPU; the Ultra-Scale Playbook parallelism ladder (DP → ZeRO-1/2/3 or FSDP → tensor parallelism within a node → sequence/context parallelism with ring attention → pipeline parallelism with bubble ratio `(p−1)/m` → expert parallelism for MoE); DCGM GPU telemetry; cost guards (Spot VMs, budgets, auto-shutdown) | 💥 An input-pipeline-bound GPU (low SM activity in DCGM) → fix with more loader workers and prefetching | `google.cloud.aiplatform.CustomJob`, `torchrun`, `torch.distributed.fsdp`, DCGM metrics |

**🎯 Mini-project — "Train your own tiny GPT and write its model card":** architecture, data, compute used, loss curves, sample outputs, limitations and intended use — plus a one-page napkin-math sheet that predicts parameters, training memory and KV-cache size, checked against measurements.

**Grounding:** Tier 1 `Building LLMs` — attention FLOPs and memory, FlashAttention tiling with online softmax, MHA/MQA/GQA/MLA KV-cache formulas and the tensor-parallel limit, RoPE, SwiGLU sizing, MoE routing, load balancing and expert parallelism; Ultra-Scale Playbook memory anatomy and formulas, activation recomputation, ZeRO/FSDP and TP/SP/CP/PP/EP. Tier 1 `Gemini Enterprise Agent Platform — P1` — CustomJob, worker pools, Reduction Server, Experiments/TensorBoard. Tier 2 — *Attention Is All You Need*, *The Annotated Transformer*, *The Illustrated Transformer*, the RoPE, GQA, online-softmax, FlashAttention, sparse-MoE, Switch Transformers and Mixtral papers; the PyTorch SDPA documentation; Karpathy's nanoGPT and *Neural Networks: Zero to Hero*; Transformer Explainer.

**Go deeper:** [`workshops/agent-platform-mlops/`](../workshops/agent-platform-mlops/) (distributed custom training on Agent Platform).

---

### Folder 07: Tokenization

> **Core question:** *How does text (and images, audio and video) become the integer sequences a model actually sees — and what breaks because of it?*

**Why an AI engineer cares**

- **Tokens are the unit of cost, latency and context limits.** Gemini rules of thumb (Tier 1 — always re-check the live docs): text ≈ 4 characters per token; an image with both sides ≤ 384 px costs 258 tokens, larger images are tiled into 768 × 768 tiles of 258 tokens each; video ≈ 263 tokens/second; audio ≈ 32 tokens/second; PDFs ≈ 258 tokens/page.
- Many "the LLM is dumb" moments are **tokenization artifacts**: letter counting, arithmetic, trailing spaces, the multilingual "token tax", special-token injection.
- **Vocabulary size is an architecture and cost decision:** embedding and LM-head parameters scale with `h·V`, the LM-head logits cost about `6·B·s·h·V` FLOPs per training step, and Megatron-LM pads vocabularies to multiples of 1024 for GEMM efficiency (Tier 1).
- Tokens-per-character is also a **data-quality signal** used to drop "extreme-tokenized" junk documents (Tier 1, GneissWeb / FineWeb sources).

**You will be able to**

1. Explain characters vs words vs bytes vs subwords, and Unicode vs UTF-8.
2. Implement byte-level BPE training, encoding and decoding with round-trip guarantees.
3. Compare BPE, WordPiece and Unigram tokenizers and measure fertility and compression per language and for code.
4. Diagnose tokenization failure modes, including security-relevant ones.
5. Handle tokens in production: chat templates, chunking, budgeting, costing and caching.

| # | Notebook | 🛠️ Step-by-step build | 💥 Break / 🎛️ Play | Key APIs |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `01_text_to_numbers_chars_words_bytes.ipynb` | Character, word and byte vocabularies from scratch; Unicode code points vs UTF-8 bytes; normalization (NFKC, case, whitespace); out-of-vocabulary problems; "classic" tokenization with `CountVectorizer` analyzers `word` / `char` / `char_wb`, the default `token_pattern` `(?u)\b\w\w+\b`, and the hashing trick (`HashingVectorizer`, `n_features = 2**20`, `alternate_sign`) | 💥 Emoji, accents and CJK text in a word-level tokenizer; hash collisions; the default token pattern silently dropping one-character tokens such as "a", "I" and single digits | `str.encode`, `unicodedata`, `CountVectorizer`, `HashingVectorizer` |
| 2 ⚡ | `02_bpe_from_scratch.ipynb` | A byte-level BPE trainer (count pairs → merge the most frequent → repeat), encoder and decoder (minbpe-style); regex pre-tokenization (GPT-style split pattern); special tokens; property tests that `decode(encode(s)) == s` on random Unicode; compare merges and compression with `tiktoken` (`o200k_base`) | 🎛️ Watch merges assemble words on a toy corpus. 💥 Train on English only → fertility explodes on Portuguese and on Python code | `regex`, `tiktoken` |
| 3 ⚡ | `03_tokenizer_zoo_bpe_wordpiece_unigram.ipynb` | WordPiece (BERT), Unigram LM (SentencePiece / T5), byte-level BPE (GPT / Llama) and large SentencePiece vocabularies (`XLMRobertaTokenizer` 250k Apache-2.0 stand-in; Gemma ≈ 262k entries, gated); the Hugging Face `tokenizers` pipeline (normalizer → pre-tokenizer → model → post-processor → decoder); fertility (tokens/word) and bytes/token across languages, code and math; a vocabulary-size trade-off calculator | 🎛️ A "token tax" dashboard per language. 💥 The same sentence costs very different amounts across tokenizers and languages | `tokenizers`, `sentencepiece`, `transformers.AutoTokenizer` |
| 4 | `04_tokenization_failure_modes.ipynb` | Counting letters ("strawberry"), digits and arithmetic (number chunking), leading/trailing whitespace and prompt-boundary effects, under-trained "glitch" tokens, **special-token injection** (users typing chat-control strings), homoglyphs and zero-width characters for filter evasion, partial UTF-8 when streaming | 💥 The whole notebook is a break-it lab; every failure gets a mitigation (tool use for counting, input normalization, special-token escaping) | `tiktoken`, `transformers` |
| 5 ⚡ | `05_tokens_in_production.ipynb` | Chat templates (`apply_chat_template`, returning a `BatchEncoding` in transformers 5 when `tokenize=True`), BOS/EOS, padding and attention masks, truncation strategies; token-aware chunking for RAG (fixed, recursive, structure-aware, overlap); context budgeting (system prompt + history + tools + retrieved chunks + output reserve); a cost calculator for input, output, cached and thinking tokens; streaming detokenization | 💥 A wrong chat template → silent quality drop; chunks that split tables and code blocks | `AutoTokenizer.apply_chat_template`, `learnkit.meters` |
| 6 | `06_train_a_domain_tokenizer.ipynb` | Train a BPE tokenizer with Hugging Face `tokenizers` on this repository's code and docs vs a general-purpose tokenizer; compare compression; retrain the Folder 06 tiny GPT with both and compare **bits-per-byte** (a tokenizer-independent metric, as used by nanochat); when a custom tokenizer is worth it (rarely for API users, sometimes for small domain models) | 💥 Comparing perplexities across different tokenizers (invalid) → switch to bits-per-byte | `tokenizers.trainers.BpeTrainer` |
| 7 | `07_scale_on_gcp_gemini_tokens.ipynb` ☁️ | Gemini `count_tokens` before sending and `usage_metadata` after (`prompt_token_count`, `candidates_token_count`, `thoughts_token_count`, `cached_content_token_count`, `total_token_count`); offline counting with the SDK's `LocalTokenizer`; multimodal token rules measured on real files; implicit caching vs explicit `CachedContent` with a TTL (up to a 90% discount on cached input tokens — see [`demos/adk-context-caching/`](../demos/adk-context-caching/)); Batch inference at 50% cost; a Spark ML pipeline (`RegexTokenizer` → `StopWordsRemover` → `NGram` → `HashingTF` / `CountVectorizer` → `IDF`) for corpus-scale token statistics | 💥 A chat loop that re-sends the whole history every turn → cumulative tokens grow quadratically with turns; fix with caching and compaction | `google.genai`, `client.models.count_tokens`, `pyspark.ml.feature` |

**🎯 Mini-project — "Token cost auditor":** given a log of prompts, attribute tokens to system prompt, history, tool definitions and retrieved chunks, then propose and quantify savings (caching, trimming, compression, batch).

**Grounding:** Tier 1 `Google ADK + AI Engineering` — Gemini token rules, `count_tokens`, `usage_metadata`, the *Counting_Tokens* cookbook, context-caching thresholds and discounts. Tier 1 `Building LLMs` — FineWeb token counting with the GPT-2 tokenizer (15T tokens), vocabulary-size formulas, tokens-per-character filters. Tier 1 `Scikit-Learn: Preprocessing, Pipelines & Metrics` — vectorizers and the hashing trick. Tier 1 `Apache Spark ML & PySpark ML` — PySpark 4.2 text featurization. Tier 2 — `tiktoken`, Hugging Face `tokenizers`, SentencePiece, minbpe, the Gemini `LocalTokenizer` docs, nanochat.

**Go deeper:** [`demos/adk-context-caching/`](../demos/adk-context-caching/), [`demos/vertex-consumption-options/`](../demos/vertex-consumption-options/) (Batch / Flex / Priority pricing), [`workshops/apache-spark-ml/`](../workshops/apache-spark-ml/).

---

### Folder 08: Embeddings

> **Core question:** *How do we represent meaning as vectors so that "similar" becomes "close" — and how do we search millions of them quickly and well?*

**Why an AI engineer cares**

- Embeddings power **semantic search, RAG retrieval, semantic routing and caching, deduplication, clustering, recommendation and zero-shot classification**.
- Production choices are trade-offs (Tier 1): model and task type; dimensionality (Matryoshka truncation from 3,072 to 768 dimensions cuts vector storage by 75% with only a marginal MTEB drop in the Gemini docs); normalization; index type; **hybrid dense + sparse retrieval**; reranking; and **re-embedding migrations** — vectors from different models (e.g., `gemini-embedding-001` vs `gemini-embedding-2`) are incompatible.
- **Embeddings + a linear head = a cheap classifier at scale:** FineWeb-Edu scored a 15T-token corpus with a linear regressor on frozen embeddings, trained on ~410k LLM-generated annotations (Tier 1).

**You will be able to**

1. Explain why one-hot / bag-of-words fails and how distributional semantics yields dense vectors.
2. Train word2vec and a contrastive sentence-embedding objective from scratch.
3. Build and evaluate semantic and hybrid search (recall@k, MRR, nDCG).
4. Implement ANN indexes (LSH, IVF, PQ) and tune HNSW / IVF recall–latency–memory trade-offs.
5. Choose, fine-tune and operate embedding models in production.

| # | Notebook | 🛠️ Step-by-step build | 💥 Break / 🎛️ Play | Key APIs |
| :---: | :--- | :--- | :--- | :--- |
| 1 ⚡ | `01_from_one_hot_to_dense_vectors.ipynb` | One-hot and bag-of-words limits (word order lost; "car" and "automobile" are orthogonal); co-occurrence matrix → PPMI → truncated SVD = your first embeddings; cosine vs dot product vs Euclidean distance; normalization | 🎛️ Nearest neighbors and analogies in the SVD space. 💥 Raw counts dominated by frequent words → fix with PPMI | `numpy`, `TruncatedSVD` |
| 2 | `02_word2vec_from_scratch.ipynb` | Skip-gram with negative sampling in PyTorch on Dolly-15k / 20 Newsgroups (or a `https://mattmahoney.net/dc/text8.zip` slice when cached); frequent-word subsampling; similarity and analogy evaluation; compare with Spark ML `Word2Vec` (skip-gram with hierarchical softmax; defaults `vectorSize=100`, `windowSize=5`, `minCount=5`; `findSynonyms`; guarded optional cell locally, full run in 08 ☁️) | 🎛️ A 2-D projection explorer. 💥 Measure social bias in analogies (occupation–gender) and discuss mitigations | `torch.nn.Embedding`, `pyspark.ml.feature.Word2Vec` (optional) |
| 3 ⚡ | `03_contextual_and_sentence_embeddings.ipynb` | Static vs contextual vectors ("bank" in two sentences) with a small encoder; CLS vs mean pooling; **InfoNCE contrastive loss from scratch** (in-batch negatives, temperature); sentence-transformers with `all-MiniLM-L6-v2` and a Matryoshka projection head (Apache-2.0 stand-in for gated EmbeddingGemma: 308M parameters, 768-d, Matryoshka truncation to 512/256/128, task prompts); a truncate-and-renormalize quality curve | 💥 Mixing query and document prompts; comparing vectors from different models; forgetting to re-normalize after truncation | `sentence_transformers.SentenceTransformer` |
| 4 ⚡ | `04_semantic_search_from_scratch.ipynb` | "Search this repo": chunk Markdown docs → embed → brute-force top-k in NumPy; a small labeled query set; recall@k, MRR and nDCG from scratch; a BM25 baseline; **hybrid search with Reciprocal Rank Fusion** ($\sum 1/(k + \text{rank})$ with $k = 60$); cross-encoder reranking; error analysis | 💥 Exact identifiers (error codes, SKUs, flag names) where dense retrieval fails and BM25 wins — the reason hybrid search exists | `numpy`, `bm25s`, `sentence_transformers.CrossEncoder` |
| 5 | `05_vector_indexes_and_ann.ipynb` | Why brute force breaks at scale; random-hyperplane LSH and IVF (k-means coarse quantizer) from scratch; product quantization with asymmetric distance computation (ADC) from scratch; HNSW and IVF-PQ with FAISS; scalar and binary quantization of embeddings; recall vs latency vs memory curves | 🎛️ `nprobe`, `efSearch` and `M` knobs vs recall@10. 💥 A cosine index over unnormalized vectors; post-filtering after ANN silently loses results (→ pre-filtering) | `faiss.IndexHNSWFlat`, `faiss.IndexIVFPQ` |
| 6 | `06_embeddings_for_ai_engineers.ipynb` | Semantic router (compare with [`demos/adk-model-routing/`](../demos/adk-model-routing/)), semantic cache, zero-shot classification with label embeddings, a mini **FineWeb-Edu-style quality classifier** (LLM-annotate a few hundred docs → linear head on frozen embeddings → filter a corpus), deduplication, OOD detection; choosing a model (MTEB as a starting point, then your own eval), the cost of dimensions, re-embedding migrations | 💥 Semantic-cache hits across tenants (a privacy leak) → scope cache keys per tenant | `sentence-transformers`, `LogisticRegression`, `learnkit.llm()` |
| 7 | `07_fine_tune_an_embedding_model.ipynb` | Fine-tune a small sentence-transformer on domain query–passage pairs (synthetic pairs generated by an LLM) with `MultipleNegativesRankingLoss`; hard-negative mining; before/after evaluation with the notebook-04 harness (CPU-feasible at small scale, GPU optional) | 💥 Training pairs that leak evaluation queries → inflated gains | `SentenceTransformerTrainer`, `losses.MultipleNegativesRankingLoss` |
| 8 | `08_scale_on_gcp_embeddings_and_vector_search.ipynb` ☁️ | **Gemini embeddings:** `gemini-embedding-001` (text, 2,048 input tokens, `task_type` such as `RETRIEVAL_DOCUMENT`, `RETRIEVAL_QUERY`, `CODE_RETRIEVAL_QUERY`, `QUESTION_ANSWERING`, `FACT_VERIFICATION`; manual L2 normalization after truncation) and `gemini-embedding-2` (multimodal, 8,192 tokens, task instructions as input prefixes, automatic normalization when truncated); `output_dimensionality` (768 / 1536 / 3072 recommended); Batch API at 50% cost. **BigQuery:** `AI.GENERATE_EMBEDDING` / `AI.EMBED`; `CREATE VECTOR INDEX` (`IVF` for small query batches, ScaNN-based `TREE_AH` for large batches, `STORING` columns for pre-filtering); `VECTOR_SEARCH` (`top_k`, `fraction_lists_to_search`, `use_brute_force`) with recall measured against brute force; autonomous embedding generation + `AI.SEARCH`. **Agent Platform:** Agent Retrieval (formerly Vector Search 2.0) hybrid search (`rrf_ranking_alpha`) and RAG Engine corpora (default chunking 1,024 tokens with 256 overlap; ranking-API rerankers). **Spark:** `Word2Vec` + `BucketedRandomProjectionLSH` / `MinHashLSH` (`approxSimilarityJoin`, `approxNearestNeighbors`) | 💥 Recall collapses when `fraction_lists_to_search` is too small → measure it and tune | `google.genai` embeddings, `CREATE VECTOR INDEX`, `VECTOR_SEARCH`, `AI.SEARCH`, `pyspark.ml.feature` |

**🎯 Mini-project — "Ask this repo" retrieval engine:** hybrid retrieval over this repository with an evaluation report (recall@5, nDCG@10, p95 latency, cost) — it becomes the retrieval layer of the suggested Folder 13 (RAG).

**Grounding:** Tier 1 `Google ADK + AI Engineering` — Gemini Embeddings API (models, task types, Matryoshka dimensions, normalization rules, Batch API) and the `hybrid-search.ipynb` notebook (dense + sparse, RRF). Tier 1 `BigQuery Docs — P1` — `AI.GENERATE_EMBEDDING`, `AI.EMBED`, `AI.SIMILARITY`, vector indexes, `VECTOR_SEARCH`, recall measurement, `AI.SEARCH`, autonomous embedding generation, imported ONNX/TensorFlow embedding models, the SQL RAG pattern. Tier 1 `Gemini Enterprise Agent Platform — P1` — Agent Retrieval, RAG Engine chunking and retrieval configuration (`top_k`, `vector_distance_threshold`, metadata filters), rerankers, hybrid search. Tier 1 `Apache Spark ML & PySpark ML` — `Word2Vec` and LSH. Tier 1 `Building LLMs` — the FineWeb-Edu classifier. Tier 2 — sentence-transformers, the EmbeddingGemma model card, FAISS, MTEB, the product-quantization paper (asymmetric distance computation).

**Go deeper:** [`demos/adk-model-routing/`](../demos/adk-model-routing/) (semantic routing), [`demos/da-unstructured-insights/`](../demos/da-unstructured-insights/) (BigQuery `AI.GENERATE` + `VECTOR_SEARCH`), [`workshops/bigquery-ai-ml-bigframes/`](../workshops/bigquery-ai-ml-bigframes/) (vector search).

---

### Folder 09: Reinforcement Learning

> **Core question:** *How does an agent learn from trial, error and reward — and how are the same ideas used to align and improve LLMs?*

**Why an AI engineer cares**

- **RL is how modern LLMs are post-trained** (Tier 1, Chip Huyen / Hugging Face guidebook): RLHF trains a reward model on human preferences and optimizes the policy with PPO plus a KL penalty; **DPO** optimizes preferences directly without a separate reward model or RL loop; **RL with verifiable rewards (RLVR)** uses **GRPO**, which samples a group of answers per prompt and uses group-relative advantages instead of a learned critic.
- Gemini Enterprise Agent Platform offers **supervised fine-tuning, preference tuning and reinforcement tuning** with code- or model-based reward functions (Tier 1); Hugging Face TRL and Google's JAX-native Tunix are the open-source paths (Tier 2).
- **Bandits are everyday production tools:** prompt and model A/B tests, adaptive routing, recommendations.
- **Reward hacking (Goodhart's law)** is the same failure mode in game agents, RLHF'd chatbots and over-optimized agent evals.

**You will be able to**

1. Formalize problems as bandits and MDPs; implement value iteration, Q-learning and SARSA.
2. Implement DQN and REINFORCE/PPO, and use Stable-Baselines3 with the Gymnasium API correctly.
3. Explain RLHF, DPO and GRPO mathematically and implement their losses from scratch.
4. Run small DPO / GRPO experiments with TRL — and know when managed tuning (or no tuning) is the better choice.

**Part A — classic RL (Gymnasium + Stable-Baselines3)**

| # | Notebook | 🛠️ Step-by-step build | 💥 Break / 🎛️ Play | Key APIs |
| :---: | :--- | :--- | :--- | :--- |
| 1 ⚡ | `01_bandits_and_exploration.ipynb` | ε-greedy, UCB1 and Thompson sampling from scratch; regret curves over seeds; a bandit that chooses among three prompts (or models) from thumbs-up feedback, including non-stationary drift; a **LinUCB contextual bandit** that routes prompts to model tiers from prompt features under a cost budget, compared with context-free UCB1 | 🎛️ True-reward-rate sliders. 💥 `ε = 0` → locked into a bad arm; drift without discounting | `numpy` |
| 2 | `02_mdps_and_dynamic_programming.ipynb` | States, actions, rewards, transitions and discount γ; Bellman equations; policy evaluation, policy iteration and value iteration on `FrozenLake-v1` (slippery and not); the Gymnasium API (`reset(seed=...)` → `(obs, info)`; `step()` → `(obs, reward, terminated, truncated, info)`) | 🎛️ Value heatmaps and policy arrows. 💥 Treating `truncated` like `terminated` (wrong bootstrapping); `γ = 1` on an unbounded horizon | `gymnasium` |
| 3 | `03_q_learning_and_sarsa.ipynb` | Tabular Q-learning (off-policy) vs SARSA (on-policy) on `CliffWalking-v1` (wrapped with `TimeLimit(max_episode_steps=500)`; optimal-but-risky vs safe paths) and `Taxi-v4` (replacing deprecated `Taxi-v3` in Gymnasium 1.4); ε schedules; learning curves across seeds with confidence bands | 💥 Learning rate too high; no exploration decay; evaluating with `ε > 0` | `gymnasium` |
| 4 | `04_deep_q_networks.ipynb` | DQN from scratch in PyTorch on `CartPole-v1` (replay buffer, target network, Huber loss, ε-greedy) → Stable-Baselines3 `DQN`; compare learning curves | 💥 Remove the target network or the replay buffer → unstable learning; unscaled rewards | `torch`, `stable_baselines3.DQN` |
| 5 ⚡ | `05_policy_gradients_and_ppo.ipynb` | REINFORCE from scratch (log-derivative trick, baselines, advantages) → actor-critic → the PPO clipped objective line by line → Stable-Baselines3 `PPO` on `CartPole-v1` (optional `LunarLander-v3` guarded by `find_spec("Box2D")`); KL and entropy monitoring | 💥 **Reward hacking:** a mis-specified shaping reward yields a degenerate policy — the same failure as RLHF over-optimization | `stable_baselines3.PPO` |

**Part B — RL for LLMs (post-training)**

| # | Notebook | 🛠️ Step-by-step build | 💥 Break / 🎛️ Play | Key APIs |
| :---: | :--- | :--- | :--- | :--- |
| 6 ⚡ | `06_preferences_reward_models_and_dpo.ipynb` | Bradley–Terry from scratch; a tiny reward model on synthetic preference pairs; the RLHF pipeline (SFT → reward model → PPO with a KL penalty); derive and implement the **DPO loss** from scratch on the Folder 06 tiny GPT (or a 2-minute micro-trained stand-in when no checkpoint is cached); then TRL `DPOTrainer` + LoRA (PEFT) on `SmolLM2-135M-Instruct` (Apache-2.0, with `learnkit.compat.ensure_trl_cpu_support()` and `bf16=False` on CPU) or Gemma 3 270M (license acceptance required) with a small preference slice | 💥 `β` too small → drift and verbosity; over-optimizing a learned reward model (Goodhart) | `trl.DPOTrainer`, `peft.LoraConfig` |
| 7 | `07_grpo_and_verifiable_rewards.ipynb` | RLVR with programmatic rewards (format + correctness); **GRPO from scratch** on a fresh arithmetic `TinyGPT` vocabulary (`"0123456789+=\n"`) for two-digit addition: sample a group per prompt, advantage = `(r − mean) / std`, clipped policy-ratio update + KL; then TRL `GRPOTrainer` on a GSM8K slice with a small instruct model (comparing DeepSeekMath `loss_type="grpo", beta=0.04` against TRL 1.15's default `loss_type="dapo", beta=0.0`; CPU "smoke mode", GPU recommended) | 💥 A format-only reward → reward hacking; length bias; entropy collapse | `trl.GRPOTrainer` |
| 8 | `08_scale_on_gcp_tuning_and_rl.ipynb` ☁️ | Gemini **supervised fine-tuning → preference tuning** (JSONL with chosen/rejected responses) **→ reinforcement tuning** with a code-based reward function (validate the reward on sample prompts first) on Agent Platform; Model Garden LoRA/QLoRA recipes for Gemma; BigQuery ML supervised tuning of a remote Gemini model (`prompt_col`, `input_label_cols`, `max_iterations`, `evaluation_task`) evaluated with `ML.EVALUATE(..., STRUCT('CLASSIFICATION' AS task_type))`; Tunix (JAX) GRPO on TPU as the open-source scale path | 💥 Tuning when RAG or better prompting would do — compare cost, quality and maintenance with the decision framework from Folder 15 | Agent Platform tuning SDK, `CREATE MODEL ... REMOTE WITH CONNECTION`, `ML.EVALUATE` |

**🎯 Mini-project — "Teach the tiny GPT to add":** pretrain (Folder 06) → SFT on addition prompts → GRPO with a verifiable reward → plot accuracy vs steps, then hunt for reward hacking in the samples.

**Grounding:** Tier 1 `Google ADK + AI Engineering` — post-training (SFT, RLHF with reward model + PPO + KL, DPO, GRPO / reinforcement fine-tuning), PEFT (LoRA, QLoRA), distillation, model merging, and the prompting vs RAG vs fine-tuning framework. Tier 1 `Gemini Enterprise Agent Platform — P1` — supervised, preference and reinforcement tuning (code- or model-based rewards, reward validation, continuous tuning), TRL for Gemma, LoRA/QLoRA, Model Garden. Tier 1 `BigQuery Docs — P1` — tuned remote models and `ML.EVALUATE` task types (`TEXT_GENERATION`, `CLASSIFICATION`, `SUMMARIZATION`, `QUESTION_ANSWERING`). Tier 2 — Gymnasium and Stable-Baselines3 2.x docs, the Hugging Face Deep RL Course, Sutton & Barto, TRL docs, Tunix, the LinUCB paper (contextual bandits), the DeepSeekMath paper (GRPO).

**Go deeper:** [`workshops/google-adk-advanced/`](../workshops/google-adk-advanced/) (evaluation), the suggested Folder 15 (fine-tuning).

---

## 6. Suggested Additional Folders

The nine core folders teach the **machinery**. Applied AI engineering also needs the **systems layer** around foundation models — and the classic NLP toolkit that often replaces an LLM call outright. Chip Huyen's *AI Engineering* chapter map (Tier 1) — foundation models and sampling → evaluation → prompt engineering and security → RAG and agents → fine-tuning → dataset engineering → inference optimization → architecture and user feedback — maps directly onto Folders 11–20. Folder 10 comes first because cheap, deterministic text processing (BM25, NER, encoders, redaction) feeds RAG, evaluation and guardrails.

| Priority | Folder | Why it matters | Builds on |
| :---: | :--- | :--- | :--- |
| **A** | `10-nlp-foundations/` | n-grams, BM25, NER, modern encoders and PII redaction — the fast, cheap and deterministic tools that sit next to (or replace) an LLM call | 02, 06, 07 |
| **A** | `11-llm-internals-and-generation/` | Decoding, logits, KV cache and structured generation explain most LLM behavior and cost | 06, 07 |
| **A** | `12-prompt-and-context-engineering/` | The highest-leverage, lowest-cost way to change system behavior | 11 |
| **A** | `13-retrieval-augmented-generation/` | The default pattern for grounding LLMs in private, fresh data | 08, 10, 12 |
| **A** | `14-evaluation-and-llm-as-judge/` | "Evals are the primary bottleneck" for shipping AI applications (Tier 1) | 02, 13 |
| **A** | `16-agents-and-tool-use/` | Tool calling, memory, multi-agent patterns, MCP and A2A | 12, 13, 14 |
| **B** | `15-fine-tuning-and-post-training/` | When and how to change weights cheaply (SFT, LoRA/QLoRA, distillation, merging) | 06, 09 |
| **B** | `17-inference-optimization-and-serving/` | TTFT/TPOT, the roofline, quantization, batching, speculative decoding, serving engines and serving economics | 06, 11 |
| **B** | `18-guardrails-security-and-llmops/` | Prompt injection, guardrails, Model Armor, OpenTelemetry tracing, feedback flywheels | 14, 16 |
| **B** | `00-math-for-ai/` | An optional primer that removes the math anxiety blocking the rest | — |
| **C** | `19-dataset-engineering-and-synthetic-data/` | Data quality beats quantity; LLM annotation, synthetic data, decontamination | 01, 08 |
| **C** | `20-multimodal-ai/` | Images, audio, video and documents as tokens and embeddings | 05, 08 |

**Also consider (cross-links rather than new folders):** time series and forecasting (BigQuery ML `ARIMA_PLUS` and TimesFM-based `AI.FORECAST`), recommender systems (Spark `ALS` in [`workshops/apache-spark-ml/`](../workshops/apache-spark-ml/), BQML `MATRIX_FACTORIZATION`), graph ML and GraphRAG ([`workshops/bigquery-graph/`](../workshops/bigquery-graph/)), MLOps pipelines ([`workshops/agent-platform-mlops/`](../workshops/agent-platform-mlops/)) and causal inference / experimentation (a natural extension of the Folder 09 bandits notebook).

### Suggested Folder 10: NLP Foundations (Priority A)

> *Which language tasks are solved faster, cheaper and more reliably without an LLM — and how do classic NLP and modern encoders work next to one?*

Builds on Folders 02, 06 and 07. Small models still win many production text tasks on cost, latency, determinism and privacy: DistilBERT keeps about 97% of BERT's language-understanding performance while being 40% smaller and 60% faster, and a 97%-accurate answer in 0.1 s often beats a 99%-accurate one in 2 s (Tier 1, *Google ADK + AI Engineering*; DistilBERT figures also in its paper). Folder 13 reuses this folder's BM25 and Folder 18 its redaction pipeline.

1. `01_ngram_language_models.ipynb` — count-based bigram and trigram models from scratch (makemore-style); add-k smoothing and backoff; perplexity on held-out text; sampling; why sparsity caps n-grams and motivated neural language models (Folder 06). 💥 Unseen n-grams → zero probability → infinite perplexity until smoothing is added.
2. `02_tfidf_and_bm25_from_scratch.ipynb` ⚡ — TF-IDF and Okapi BM25 from scratch (term-frequency saturation `k1`, length normalization `b`); parity with `TfidfVectorizer` and `bm25s`; where lexical search beats dense retrieval (IDs, error codes, rare terms). 💥 `b = 0` → long documents dominate the rankings.
3. `03_sequence_labeling_and_ner.ipynb` — BIO tags; a token-classification head on a small encoder; aligning word labels to subword tokens (label `-100` on continuation tokens); entity-level precision, recall and F1 with `seqeval`. 💥 Token-level accuracy looks great while entity-level F1 is poor.
4. `04_modern_encoders_for_classification_and_extraction.ipynb` ⚡ — fine-tune ModernBERT (8,192-token context) for classification; SetFit few-shot classification from 8–16 labeled examples per class; GLiNER zero-shot NER with custom entity types; compare accuracy, p50/p95 latency and cost per 1k requests with an LLM prompt (via `learnkit.llm()`).
5. `05_hybrid_pii_redaction_pipeline.ipynb` ⚡ — regex + checksum validation (Luhn for card numbers) + NER, merged Presidio-style with confidence scores and typed placeholders; precision and recall on a synthetic PII set; comparison with an LLM redactor; where it runs in an agent (e.g., an ADK `before_model_callback`, so raw PII never reaches the model). 💥 Regex-only misses names, NER-only misses formatted IDs, and over-redaction destroys the task.
6. `06_encoders_vs_llms_for_ai_engineers.ipynb` — a decision matrix (cost, latency, determinism, privacy, labeled-data needs); distilling LLM labels into an encoder (soft vs hard labels); a cascade (encoder first, LLM only on low confidence) and its cost–quality curve.
7. `07_scale_on_gcp_nlp_services.ipynb` ☁️ — BigQuery `ML.UNDERSTAND_TEXT` over a Cloud Natural Language remote model (`REMOTE_SERVICE_TYPE = 'CLOUD_AI_NATURAL_LANGUAGE_V1'`; `ANALYZE_ENTITIES`, `ANALYZE_ENTITY_SENTIMENT`, `ANALYZE_SENTIMENT`, `ANALYZE_SYNTAX`, `CLASSIFY_TEXT`), `ML.TRANSLATE` (Cloud Translation), `ML.PROCESS_DOCUMENT` (Document AI), and `AI.GENERATE` with `output_schema` or `AI.GENERATE_TABLE` for LLM-based extraction; Sensitive Data Protection and Model Armor for PII (→ Folder 18). 💥 A remote-model function over a whole table without `LIMIT` → one billed API call per row; count rows and test on a sample first.

### Suggested Folder 11: LLM Internals and Generation (Priority A)

> *What happens between "prompt in" and "tokens out" — and which knobs control it?*

1. `01_anatomy_of_a_small_llm.ipynb` — open Gemma 3 270M or SmolLM2-135M: embeddings, blocks, LM head, tied weights; why ≈ 170M of Gemma 3 270M's parameters are embeddings (a 256k vocabulary).
2. `02_next_token_prediction_and_logits.ipynb` — logits → softmax → probabilities; a "logit lens" over intermediate layers (`output_hidden_states=True`); perplexity.
3. `03_decoding_strategies.ipynb` ⚡ — greedy, beam, temperature, top-k, top-p and min-p from scratch; repetition penalties; seeds and nondeterminism. 💥 Low-temperature repetition loops.
4. `04_kv_cache_and_generation_speed.ipynb` ⚡ — add a KV cache to the tiny GPT; measure prefill vs decode (TTFT vs TPOT); KV memory = `2 · layers · kv_heads · head_dim · seq_len · batch · bytes`; GQA savings.
5. `05_structured_and_constrained_generation.ipynb` ⚡ — JSON-schema-constrained decoding from scratch (mask invalid tokens), then Pydantic + Gemini `response_schema`.
6. `06_long_context_and_its_limits.ipynb` — needle-in-a-haystack and "lost in the middle" experiments, RoPE scaling, context rot, the cost of long prompts.
7. `07_scale_on_gcp_gemini_generation_controls.ipynb` ☁️ — `temperature`, `top_p`, `top_k`, `seed`, `candidate_count`, `max_output_tokens`, `stop_sequences`, `response_logprobs` / `logprobs`, thinking controls (`thinking_budget` / `thinking_level`, thought summaries, thought signatures), structured output; a "don't copy old habits" lesson: the Gemini 3 docs recommend keeping `temperature` at its default of 1.0 (Tier 1).

### Suggested Folder 12: Prompt and Context Engineering (Priority A)

> *How do I give a model exactly the instructions and context it needs — no more, no less?*

1. `01_prompt_anatomy_and_patterns.ipynb` ⚡ — system instructions, role, task, constraints, few-shot examples, output format; chain-of-thought; prompts as versioned code.
2. `02_structured_outputs_and_function_calling.ipynb` ⚡ — Pydantic schemas; function-calling modes `AUTO`, `ANY` (with `allowed_function_names`), `NONE` and `VALIDATED`; tool docstrings as prompts.
3. `03_prompt_optimization_with_evals.ipynb` — eval-driven iteration on a golden set; automatic prompt optimization (GEPA-style reflective search); A/B comparison with bootstrap CIs.
4. `04_context_engineering.ipynb` ⚡ — the context window as a budget: selection, compaction/summarization, just-in-time retrieval, tool-result clearing, sub-agent isolation; "context rot" experiments.
5. `05_caching_layout_and_cost.ipynb` — static-prefix-first layouts for cache hits, implicit vs explicit caching, Batch / Flex / Priority consumption (see [`demos/vertex-consumption-options/`](../demos/vertex-consumption-options/)).
6. `06_prompt_injection_basics.ipynb` — direct and indirect injection, separating data from instructions, delimiting/"spotlighting", least-privilege tools (deep dive in Folder 18).
7. `07_scale_on_gcp_prompt_optimization.ipynb` ☁️ — Agent Platform / Agent Studio prompt optimizers (zero-shot, few-shot, data-driven) and eval-driven instruction optimization with ADK / agents-cli.

### Suggested Folder 13: Retrieval-Augmented Generation (Priority A)

> *How do we ground an LLM's answers in our own data — and prove it?*

1. `01_naive_rag_from_scratch.ipynb` ⚡ — retrieve with the Folder 08 engine → assemble context → generate with citations; a RAG failure taxonomy.
2. `02_parsing_and_chunking.ipynb` — fixed, recursive, structure-aware and semantic chunking; PDFs and tables; metadata; a chunk-size sweep scored by retrieval metrics.
3. `03_advanced_retrieval.ipynb` ⚡ — hybrid + RRF, reranking, query rewriting, HyDE, multi-query, parent-document retrieval, metadata filters.
4. `04_rag_evaluation.ipynb` ⚡ — retrieval metrics plus generation metrics (faithfulness/groundedness, answer relevance, citation accuracy) with an LLM judge on a golden set.
5. `05_graphrag_and_structured_retrieval.ipynb` — entity/relation extraction, graph traversal, text-to-SQL as retrieval (see [`workshops/bigquery-graph/`](../workshops/bigquery-graph/)).
6. `06_agentic_rag.ipynb` — retrieval as a tool, iterative retrieve-reflect loops, stopping criteria.
7. `07_scale_on_gcp_rag_engine_and_bigquery.ipynb` ☁️ — RAG Engine (default, Document AI layout and LLM parsers; `chunk_size` / `chunk_overlap` defaults of 1,024 / 256 tokens; `RagRetrievalConfig` with `top_k`, `vector_distance_threshold` and metadata filters; `RagManagedDb` vs Agent Retrieval vs third-party vector DBs; ranking-API vs LLM rerankers); SQL RAG in BigQuery (`VECTOR_SEARCH` → `AI.GENERATE`); grounding with Google Search and groundedness checks.

### Suggested Folder 14: Evaluation and LLM-as-Judge (Priority A)

> *How do we know an LLM system is good — and that today's change didn't make it worse?*

1. `01_eval_driven_development.ipynb` ⚡ — the AI testing pyramid (≈ 70% component/tool-schema tests, ≈ 20% trajectory and integration evals, ≈ 10% human review and red teaming — Tier 1, *Building Effective AI Testing Frameworks*); golden datasets; the eval-fix loop.
2. `02_metrics_zoo.ipynb` — exact match, F1, BLEU/ROUGE (and why they mislead), embedding similarity, functional correctness for code, confidence calibration.
3. `03_llm_as_judge_from_scratch.ipynb` ⚡ — pointwise rubrics vs pairwise side-by-side judges; position, verbosity and self-preference biases (swap order, multiple samples, majority vote); judge–human agreement (Cohen's κ); bootstrap CIs.
4. `04_agent_and_trajectory_evals.ipynb` — exact / in-order / any-order trajectory matching, trajectory precision and recall, tool-call validity; evaluate trajectory and final response **independently**; multi-turn user simulation with personas and hidden conversation plans.
5. `05_regression_evals_in_ci.ipynb` ⚡ — pytest-style eval suites, baseline vs candidate diffs, flaky-eval handling, cost budgets (the `agents-cli eval run / compare` workflow).
6. `06_error_analysis_and_loss_clusters.ipynb` — cluster failures (Folder 03) into a loss taxonomy (hallucination, instruction following, tool calling, tool-output handling) and prioritize fixes.
7. `07_scale_on_gcp_gen_ai_evaluation.ipynb` ☁️ — Gen AI evaluation service: computation-based metrics (`exact_match`, `bleu`, `rouge`, `tool_call_valid`, `tool_name_match`, `tool_parameter_key_match`, `tool_parameter_kv_match`) vs model-based metrics; adaptive vs static rubrics; trajectory metrics; multi-turn autoraters (task success, tool-use quality, trajectory quality); online monitors over live traces; loss clusters.

### Suggested Folder 15: Fine-tuning and Post-training (Priority B)

> *When should I change the model's weights — and how do I do it cheaply and safely?*

1. `01_prompting_vs_rag_vs_finetuning.ipynb` ⚡ — the 2 × 2 decision framework (external knowledge needed × behavior adaptation needed → prompting / RAG / fine-tuning / hybrid, Tier 1) with a cost, latency and maintenance comparison.
2. `02_sft_from_scratch.ipynb` — instruction formatting, chat templates, loss masking on prompt tokens, packing; SFT the tiny GPT, then TRL `SFTTrainer` on SmolLM2-135M.
3. `03_lora_and_qlora_from_scratch.ipynb` ⚡ — LoRA on a linear layer (`W + B·A`, rank `r`, scaling `α/r`); parameter savings; merging for zero inference overhead; PEFT; QLoRA concepts (4-bit NF4 base + 16-bit adapters, GPU).
4. `04_distillation_and_model_merging.ipynb` — soft-label (KL on teacher logits) vs hard-label distillation; distill LLM labels into a small classifier (Folder 02) and a small LM; merge two LoRA adapters.
5. `05_evaluating_fine_tunes.ipynb` ⚡ — held-out evals, catastrophic-forgetting checks, safety regressions, A/B vs the base model with CIs.
6. `06_scale_on_gcp_gemini_and_gemma_tuning.ipynb` ☁️ — Gemini SFT and preference tuning on Agent Platform, Gemma LoRA/QLoRA in Model Garden, BigQuery ML tuned remote models, serving tuned models and their costs.

### Suggested Folder 16: Agents and Tool Use (Priority A)

> *How do LLMs plan, call tools and act safely over many steps?*

1. `01_agent_loop_from_scratch.ipynb` ⚡ — a ReAct-style loop in ~100 lines with a fake tool registry; stopping conditions and step budgets.
2. `02_tools_and_function_calling.ipynb` ⚡ — schemas, validation, retries, idempotency, parallel calls; tool docstrings as API design.
3. `03_memory_and_state.ipynb` — session state vs long-term memory (vector / profile), summarization, privacy.
4. `04_multi_agent_patterns.ipynb` — sequential, parallel, loop/critic, router/delegation and sub-agent context isolation (see [`workshops/google-adk-intermediate/`](../workshops/google-adk-intermediate/)).
5. `05_mcp_and_a2a.ipynb` ⚡ — Model Context Protocol servers and clients (check the current spec revision) and Agent2Agent interoperability (see [`demos/adk-langchain-a2a/`](../demos/adk-langchain-a2a/)).
6. `06_human_in_the_loop_and_permissions.ipynb` — confirmations for risky tools, long-running tools, least privilege (see [`demos/adk-tools-showcase/`](../demos/adk-tools-showcase/) and [`demos/adk-subagent-permissions/`](../demos/adk-subagent-permissions/)).
7. `07_scale_on_gcp_adk_and_agent_runtime.ipynb` ☁️ — build with Google ADK, deploy to Agent Runtime, use Sessions, Memory Bank and the code-execution sandbox, inspect traces, evaluate with agents-cli (→ Folder 14).

### Suggested Folder 17: Inference Optimization and Serving (Priority B)

> *How do we make models fast and cheap enough for production?*

1. `01_latency_anatomy_and_roofline.ipynb` ⚡ — TTFT (prefill) vs TPOT and inter-token latency (decode), throughput vs latency, goodput; arithmetic intensity and a **roofline plot** that shows why prefill is compute-bound and decode is memory-bandwidth-bound; MFU vs MBU (model FLOPs vs model bandwidth utilization); measured on CPU with the tiny GPT.
2. `02_quantization_from_scratch.ipynb` ⚡ — absmax and zero-point int8, int4 group quantization, outlier handling (the `LLM.int8()` idea), FP8 formats; accuracy vs size; GGUF / llama.cpp or Ollama on CPU.
3. `03_batching_and_kv_cache_management.ipynb` — static vs dynamic vs continuous batching simulation and goodput under a latency SLO; paged KV cache (the vLLM paper reports that earlier systems wasted 60–80% of KV-cache memory to fragmentation and over-reservation); prefix caching.
4. `04_speculative_decoding.ipynb` — a draft model + verifier from scratch with two tiny GPTs; acceptance rate vs speed-up.
5. `05_serving_engines.ipynb` — vLLM / SGLang / TGI concepts; an OpenAI-compatible local server bound to `127.0.0.1:8000`; load testing (GPU optional).
6. `06_serving_economics_simulator.ipynb` ⚡ — KV-cache bytes per token → maximum concurrency per accelerator → tokens per second → cost per 1M input and output tokens; compare self-hosting with API pricing tiers (Tier 1 at research time: Batch and Flex ≈ 50% below Standard, Priority at a 75–100% premium, cached input up to 90% off — always re-check the live pricing pages) and find the break-even sustained utilization. 💥 Sizing for average instead of peak traffic → p95 latency blows through the SLO.
7. `07_scale_on_gcp_serving_and_consumption.ipynb` ☁️ — Model Garden self-deployment (vLLM, Hex-LLM, SGLang, TGI, TensorRT-LLM containers), Model-as-a-Service, model co-hosting; Gemini consumption options (Standard / Priority / Flex PayGo, Provisioned Throughput, Batch — see [`demos/vertex-consumption-options/`](../demos/vertex-consumption-options/)); DCGM metrics (SM occupancy, tensor-core and DRAM activity).

### Suggested Folder 18: Guardrails, Security and LLMOps (Priority B)

> *How do we run AI systems safely, observably and reliably in production?*

1. `01_threat_model_for_llm_apps.ipynb` — the OWASP Top 10 for LLM Applications, trust boundaries, exfiltration paths.
2. `02_prompt_injection_lab.ipynb` ⚡ — direct and indirect (RAG / tool-output) injection against a toy agent; defense in depth (input/output filters, privilege separation, confirmations, allow-lists).
3. `03_guardrail_classifiers.ipynb` ⚡ — input/output guard classifiers built with Folders 02, 08 and 10 (toxicity, PII, off-topic); thresholds, calibration and latency budgets.
4. `04_observability_with_opentelemetry.ipynb` ⚡ — OpenTelemetry GenAI semantic conventions (`gen_ai.operation.name`, token-usage attributes and metrics), spans for LLM / tool / agent steps, opt-in content capture, PII redaction.
5. `05_llmops_lifecycle.ipynb` — prompt and model versioning, canaries and rollbacks, the feedback flywheel (explicit thumbs, implicit edits and retries), drift and cost dashboards.
6. `06_scale_on_gcp_model_armor_and_monitoring.ipynb` ☁️ — Model Armor templates and floor settings; `sanitizeUserPrompt` / `sanitizeModelResponse` with the `google-cloud-modelarmor` client (prompt-injection and jailbreak detection, malicious URLs, Responsible AI filters with confidence levels, Sensitive Data Protection, `INSPECT_ONLY` vs `INSPECT_AND_BLOCK`); Agent Platform traces, online monitors and quality alerts.

### Suggested Folder 00: Math for AI (Priority B, optional primer)

> *The minimum math to read every notebook here with confidence.*

1. `01_vectors_matrices_and_shapes.ipynb` — dot products, cosine similarity, matrix multiplication as batched dot products, broadcasting, debugging shapes.
2. `02_calculus_for_learning.ipynb` — derivatives, partial derivatives, the chain rule, gradients as directions (bridge to Folder 04).
3. `03_probability_and_information.ipynb` — distributions, expectation, Bayes, entropy, cross-entropy, KL divergence (bridge to losses and KL penalties).
4. `04_statistics_for_evaluation.ipynb` — sampling, confidence intervals, the bootstrap, hypothesis tests, multiple comparisons (bridge to Folders 02 and 14).
5. `05_linear_algebra_for_embeddings.ipynb` — eigenvectors and SVD intuition, projections, low rank (bridge to PCA, LoRA and embeddings).
6. `06_numerics_and_precision.ipynb` — fp32 / bf16 / fp16 / fp8, overflow and underflow, log-sum-exp, numerical stability.
7. `07_vectorized_vs_row_based_processing.ipynb` — AoS vs SoA memory layouts, 64-byte cache lines and SIMD, Volcano iterators vs vectorized batch execution, Apache Arrow 1-bit validity bitmaps, RLE/dictionary compression pushdown, BigQuery Capacitor and BigFrames.
8. `08_hashing_and_similarity_sketches.ipynb` — unsigned vs signed MurmurHash3 feature hashing, birthday collisions, Spark `Vector.compressed` sparse-vs-dense crossover (`12 * nnz + 28 < 8 * d + 12`), universal MinHash signatures, OR-only LSH amplification (`1 - (1 - J)^L`), and random-projection buckets.
9. `09_distributed_aggregation_and_parallelism.ipynb` — associative partition summaries vs shuffles, Chan parallel `(count, mean, M2)` variance (and `float32` one-pass `-8.0` cancellation), Gramian `Correlation` & `PCA`, Greenwald–Khanna approximate quantiles (`relativeError`), Ring-AllReduce (`2 * (N - 1) / N * model_bytes`), Spark AQE skew splitting, and deterministic $N$-bucket key salting.

> **Backlog — Optional Notebook 10 (Survival, Right-Censoring & Missing-Entry Matrix Factorization):** A standalone Folder 00 notebook covering right-censored survival likelihoods (`Weibull AFT`) and weighted alternating least squares over missing entries (`ALS-WR`) remains on the backlog; self-contained derivations and verified NumPy implementations currently live in the `Going Deeper Notes` appendix of [`00-math-for-ai/concept_index.md`](00-math-for-ai/concept_index.md).

### Suggested Folder 19: Dataset Engineering and Synthetic Data (Priority C)

> *How do we build, clean and grow the datasets that make models and evals good?*

1. `01_data_quality_vs_quantity.ipynb` ⚡ — FineWeb lessons (Tier 1): trafilatura extraction, fastText language ID (score ≥ 0.65), heuristic filters (drop documents where ≤ 12% of lines end in punctuation, ≥ 10% of characters sit in duplicated lines, or ≥ 67% of lines are under 30 characters), per-snapshot MinHash deduplication (5-grams, 112 hashes = 14 buckets × 8) and why global deduplication hurt, PII anonymization.
2. `02_llm_as_annotator.ipynb` ⚡ — LLM annotation on an additive 0–5 rubric (the FineWeb-Edu approach), agreement with humans, then a cheap embedding-based classifier to scale.
3. `03_synthetic_data_generation.ipynb` — instruction and QA generation, persona and topic diversity, self-instruct, verification and filtering.
4. `04_dedup_decontamination_and_splits.ipynb` ⚡ — near-duplicate removal, benchmark decontamination with n-gram overlap, leakage-free splits.
5. `05_preference_and_eval_datasets.ipynb` — chosen/rejected pair construction, golden eval sets, labeling guidelines, data cards.
6. `06_scale_on_gcp_data_pipelines.ipynb` ☁️ — BigQuery `AI.GENERATE` / `AI.CLASSIFY` for annotation at scale, Dataproc Serverless Spark `MinHashLSH` for deduplication, Dataplex data profiling.

### Suggested Folder 20: Multimodal AI (Priority C)

> *How do models see, hear and read documents — and how do we build with that?*

1. `01_images_as_tokens.ipynb` ⚡ — patches → vision-transformer embeddings; CLIP-style contrastive image–text learning (reusing the Folder 08 InfoNCE loss).
2. `02_vision_language_models.ipynb` — how a VLM connects vision to language: a **LLaVA-style projection adapter** from scratch (a frozen vision encoder + a small trained MLP that maps image features into the language model's token-embedding space); then captioning and visual QA with a small open VLM on tiny subsets (GPU optional).
3. `03_document_understanding.ipynb` ⚡ — OCR vs native PDF understanding, layout parsing, tables → structured output.
4. `04_audio_and_speech.ipynb` — spectrograms, speech-to-text with a small model, audio token costs.
5. `05_multimodal_embeddings_and_search.ipynb` ⚡ — cross-modal retrieval with multimodal embeddings.
6. `06_scale_on_gcp_gemini_multimodal.ipynb` ☁️ — Gemini image, video, audio and PDF understanding with token accounting; `gemini-embedding-2` multimodal embeddings; BigQuery object tables + `AI.GENERATE` over images and PDFs.

---

## 7. Capstone Projects

Capstones turn folder-level skills into one shippable system. Each maps to a learning path from [§3](#3-folder-map-and-learning-paths), reuses artifacts built in the folders (no new theory), and is graded with the shared rubric at the end of this section.

| Capstone | Best for (§3 path) | Folder sequence | Final artifact |
| :--- | :--- | :--- | :--- |
| **A. nano-ChatGPT on a laptop** | Post-training specialist · Full foundations | 07 → 06 → 15 → 09 → 14 → 17 | A ≈ 10M-parameter chat model you tokenized, pretrained, fine-tuned and aligned yourself, with an eval report, a model card and a local streaming chat server |
| **B. Support Copilot** | LLM application builder | 01 → 03 → 02 → 10 → 08 → 13 → 16 → 14 → 18 | A triage + RAG + tool-using agent with guardrails, traces and a regression eval suite, deployed with Google ADK |
| **C. "Ask this repo"** | LLM application builder (fast track) | 07 → 10 → 08 → 13 → 14 → 17 (+ 16) | A cited Q&A assistant over this repository with a golden set, a cost/latency report and an MCP search tool |
| **D. Analytics copilot on BigQuery** | Data / analytics engineer → AI | 01 → 02 → 03 → 10 → 08 → 13 → 14 (☁️ notebooks) | SQL-native classification, clustering, embeddings and RAG over a public dataset, with cost guards and an eval report |

### Capstone A: nano-ChatGPT on a laptop

> *Build every stage of a chat model yourself — small enough for a CPU, complete enough to explain any production LLM.* It mirrors, at toy scale, the stages of Karpathy's nanochat (tokenizer → pretraining → mid-training → SFT → RL → KV-cached inference → web UI; Tier 2).

1. **Tokenizer (07):** train a byte-level BPE (4k–8k vocabulary) on the pretraining corpus; property-test round-trips.
2. **Pretrain (06):** a ≈ 10M-parameter GPT (RoPE, RMSNorm, SwiGLU, GQA) on TinyStories or a FineWeb-Edu sample; report **bits-per-byte**, not perplexity.
3. **SFT (15):** a chat template with special tokens, loss masking on prompt tokens, packing; a small, permissively licensed instruction set.
4. **Align (09):** DPO on synthetic preference pairs, then GRPO on a verifiable mini-task (arithmetic or a strict output format).
5. **Evaluate (14):** held-out loss, task accuracy and a position-swapped LLM-judge win rate against the SFT checkpoint, all with bootstrap CIs.
6. **Serve (17):** KV cache + int8 weight-only quantization; a streaming endpoint on `127.0.0.1:8000` with a minimal chat page (inline status messages, no native browser alerts); a TTFT/TPOT table with and without the cache.
7. **Document:** a model card and a data card (reusing the Folder 06 and Folder 01 mini-project templates).

**Done when:** GRPO beats the SFT checkpoint on the held-out verifiable task (mean of 3 seeds, 95% CI excludes 0); int8 changes validation bits-per-byte by less than 2% relative; every stage has a before/after measurement. **Stretch:** Muon vs AdamW pretraining (04), speculative decoding with a ≈ 2M-parameter draft model (17), a JAX/Flax NNX port, or a single-GPU `CustomJob` (05 ☁️) scaled out to multi-GPU DDP (06 ☁️).

### Capstone B: Support Copilot

> *A production-shaped assistant that triages, answers with citations, takes safe actions — and proves its quality.*

1. **EDA (01):** profile a synthetic support dataset (tickets, KB articles, orders) and write its data contract.
2. **Discover (03):** cluster unlabeled tickets into intents; have an LLM name the clusters.
3. **Route (02):** a classic classifier + LLM fallback cascade with a cost-justified threshold.
4. **Ground (08 → 13):** hybrid retrieval over KB articles; RAG with citations; refuse when evidence is missing.
5. **Act (16):** tools `lookup_order`, `create_ticket` and `issue_refund` (human confirmation required — see [`demos/adk-tools-showcase/`](../demos/adk-tools-showcase/)); least-privilege sub-agents (see [`demos/adk-subagent-permissions/`](../demos/adk-subagent-permissions/)).
6. **Evaluate (14):** golden sets for routing, retrieval, groundedness and trajectories; regression evals in CI.
7. **Harden and observe (10, 18):** an injection suite (including indirect injection planted inside KB articles), PII redaction with the Folder 10 regex + NER pipeline, OpenTelemetry traces; Model Armor in the ☁️ variant.
8. **Deploy:** a Google ADK agent on Agent Runtime or Cloud Run — follow [`workshops/google-adk-basics/`](../workshops/google-adk-basics/) → [`google-adk-intermediate/`](../workshops/google-adk-intermediate/) → [`google-adk-advanced/`](../workshops/google-adk-advanced/) → [`google-adk-agentcli/`](../workshops/google-adk-agentcli/).

**Done when:** the cascade's cost per 1k tickets and macro-F1 are reported against LLM-only routing; the refund tool never runs without confirmation (asserted by trajectory evals); the injection suite records zero successful attacks; groundedness meets a target fixed *before* the final evaluation run.

### Capstone C: "Ask this repo"

> *Grow the Folder 08 mini-project into a cited assistant over this repository.*

1. Structure- and token-aware chunking of Markdown and notebooks (07).
2. Hybrid retrieval (BM25 from Folder 10 + dense vectors from Folder 08) + cross-encoder reranking, scored with recall@5 and nDCG@10 (08).
3. Answers with inline citations to file paths and headings, and "I don't know" when retrieval is weak (13).
4. A 50–100-question golden set; LLM-judge faithfulness and answer relevance, calibrated against 30 human labels (14).
5. Cost and latency: static-prefix-first prompts for cache hits; p50/p95 latency and cost per question (17).
6. Optional (16): expose `search_repo` as an MCP tool for other agents.
7. UI: Streamlit on `127.0.0.1:8501` with inline status banners.

**Done when:** hybrid retrieval beats both BM25-only and dense-only retrieval on recall@5; judge–human agreement reaches Cohen's κ ≥ 0.6 before judge scores are trusted; latency and cost per question are measured, not estimated.

### Capstone D: Analytics copilot on BigQuery

> *Do the whole journey where the data already lives — SQL first, Python where it helps.*

1. BigQuery DataFrames EDA + `ML.DESCRIBE_DATA` (01 ☁️).
2. A BQML classifier with `TRANSFORM` and explainability (02 ☁️).
3. Free-text feedback → `ML.UNDERSTAND_TEXT` sentiment and entities (10 ☁️) → `AI.GENERATE_EMBEDDING` → `KMEANS` clusters named with `AI.GENERATE` (03 ☁️, 08 ☁️).
4. `CREATE VECTOR INDEX` + `VECTOR_SEARCH` + `AI.GENERATE` for SQL RAG (08 ☁️, 13 ☁️).
5. `ML.EVALUATE` plus an LLM judge on a golden set (14).
6. A cost report: bytes processed, per-row AI-function calls, `maximum_bytes_billed` guards and cleanup.

**Done when:** every query runs under a `maximum_bytes_billed` cap, the cost report matches the billing data, and the RAG answers are scored on a golden set. **Go deeper:** [`demos/da-unstructured-insights/`](../demos/da-unstructured-insights/), [`workshops/bigquery-ai-ml-bigframes/`](../workshops/bigquery-ai-ml-bigframes/), and [`workshops/bigquery-graph/`](../workshops/bigquery-graph/) for a GraphRAG stretch goal.

### Shared capstone rubric

| Dimension | What "excellent" looks like |
| :--- | :--- |
| **Correctness** | Runs end to end from a fresh clone with `uv sync` and the documented commands |
| **Evaluation rigor** | Baselines, held-out data, confidence intervals and error analysis with concrete examples |
| **Cost and latency** | Measured cost per request (or per 1k requests), p50/p95 latency, and one optimization with before/after numbers |
| **Safety and security** | Threat model, injection tests, PII handling, least-privilege tools, no secrets in git |
| **Communication** | README, architecture diagram (Mermaid), model/data cards and a 5-minute demo script |
| **Reproducibility** | Seeds, pinned `uv.lock`, `FAST_MODE` and recorded LLM fixtures for offline runs |

---

## 8. Grounding Gaps and New NotebookLMs to Build

Researching this roadmap exposed gaps in the Tier 1 knowledge base ([§0](#0-source-attribution-and-grounding-status)). Closing them **before the phase that needs them** keeps notebook authoring grounded rather than memory-driven.

| # | Gap | Affects | Proposed fix | Seed sources |
| :---: | :--- | :--- | :--- | :--- |
| G1 | Stale scikit-learn notebook IDs in rule `02` §3 | 01–04 and every future scikit-learn task | Replace them with the live IDs below (Phase 7) | `notebooklm list --json` |
| G2 | *Smol Training Playbook* present only as placeholder sources in *Building LLMs* | 04, 06, 07, 15 | Re-add the playbook (URL or PDF export), then re-ask the SmolLM3 questions (NoPE/RNoPE, APO, on-policy distillation) | [Smol Training Playbook](https://huggingface.co/spaces/HuggingFaceTB/smol-training-playbook) |
| G3 | No RL / post-training notebook | 09, 15 | New NotebookLM **"RL & Post-training — Gymnasium, SB3, TRL, PEFT, Tunix"** (before Phase 5) | gymnasium.farama.org, stable-baselines3.readthedocs.io, huggingface.co/learn/deep-rl-course, huggingface.co/docs/trl, huggingface.co/docs/peft, github.com/google/tunix + the PPO, InstructGPT, DPO and DeepSeekMath papers |
| G4 | No PyTorch / JAX notebook | 04, 05, 06, 17 | New NotebookLM **"Deep Learning Frameworks — PyTorch, Flax NNX, Optax, Keras 3"** (before Phase 2) | docs.pytorch.org/docs/stable (`torch.nn`, `torch.optim`, autograd, SDPA, `torch.compile`, `torch.export`, `torch.onnx`), docs.pytorch.org/tutorials, onnxruntime.ai, flax.readthedocs.io, optax.readthedocs.io, keras.io |
| G5 | No Hugging Face tokenizers / transformers / embeddings / modern-encoder notebook | 06, 07, 08, 10, 11, 15 | New NotebookLM **"Tokenizers, Transformers & Embeddings"** (before Phase 3) | huggingface.co/docs/tokenizers, huggingface.co/docs/transformers (chat templates, generation, KV cache, token classification), sbert.net, github.com/huggingface/setfit, github.com/urchade/GLiNER, microsoft.github.io/presidio, github.com/facebookresearch/faiss/wiki, ai.google.dev/gemma/docs/embeddinggemma |
| G6 | Gemini API developer docs only partly covered (via *Google ADK + AI Engineering*) | 07, 08, 11, 12, 17 | New NotebookLM **"Gemini API Developer Docs"** — tokens, embeddings, caching, structured output, function calling, thinking, Batch API (before Phase 4) | ai.google.dev/gemini-api/docs |
| G7 | No source for LLM security and observability standards | 14, 16, 18 | Optional NotebookLM **"LLM Security, Evaluation & Observability Standards"** | genai.owasp.org/llm-top-10, opentelemetry.io/docs/specs/semconv/gen-ai, modelcontextprotocol.io/specification, a2a-protocol.org |

**Live scikit-learn notebooks (proposed replacements for rule `02` §3)**

| Rule `02` §3 partition (stale ID) | Live notebook title | Live ID |
| :--- | :--- | :--- |
| P1 Core & User Guides (`d0fc2eb6…`) | Scikit-Learn: Core & User Guides | `ab0f0742-b5e2-4615-840a-3abea3d77ff7` |
| P2 Supervised Learning (`c8505f06…`) | Scikit-Learn: Supervised Learning & Examples | `e0e1812b-a97e-4234-840a-c25fd8a04028` |
| P3 Unsupervised & Decomposition (`07a14f66…`) | Scikit-Learn: Unsupervised Learning & Decomposition | `2f1e3943-ddf9-4bd4-96df-30aa7fb29d3d` |
| P4 Preprocessing, Metrics & Inspection (`8a885c48…`) | Scikit-Learn: Preprocessing, Pipelines & Metrics | `cfcd4add-daa0-4799-a6bb-4d71b6f521bc` |
| P5 Releases, Dev & Examples (`bf5fc5a8…`) | Scikit-Learn: Release Notes, Dev & Applications | `9aaa2c80-cb83-4671-a340-343b4898c25a` |

**Workflow for each new notebook** (workspace skill `wget-url-extractor` + the global `notebooklm` skill):

```bash
# 1) Spider a documentation site into a deduplicated, partitioned URL manifest
python3 .gemini/skills/wget-url-extractor/scripts/extract_urls_wget.py \
  --url "https://gymnasium.farama.org/" \
  --output "docs/url-manifests/gymnasium-docs-urls.json" \
  --max-depth 3 --max-urls 600 \
  --notebook-title "RL & Post-training"

# 2) Create the notebook, add the manifest's URLs as sources, wait for ingestion
notebooklm create "RL & Post-training — Gymnasium, SB3, TRL, PEFT, Tunix" --json
notebooklm source add "https://gymnasium.farama.org/api/env/" -n NOTEBOOK_ID --json
notebooklm source wait SOURCE_ID -n NOTEBOOK_ID

# 3) Smoke-test grounding before relying on it
notebooklm ask "In Gymnasium, how should terminated and truncated be handled when bootstrapping?" -n NOTEBOOK_ID --json
```

Then register each notebook in `.gemini/rules/02-grounding-and-notebooklm.md` (same table format as its existing registries) and re-run the questions that are Tier 2-only today. NotebookLM auth state (`.notebooklm/`) and URL manifests (`docs/url-manifests/`) are already git-ignored and must stay that way.

---

## 9. Phased Build Plan with Per-Phase Test Plans

> [!IMPORTANT]
> **Nothing in this section has been executed.** Per rule `01`, each phase starts only after explicit approval, and the next phase starts only after the current phase's test plan passes.

```mermaid
flowchart LR
    P0["P0 Scaffold and learnkit"] --> P1["P1 Folders 01 and 02"]
    P1 --> P2["P2 Folders 03 and 04"]
    P2 --> P3["P3 Folders 05 and 06"]
    P3 --> P4["P4 Folders 07 and 08"]
    P4 --> P5["P5 Folder 09"]
    P5 --> P6["P6 Cloud notebook pass"]
    P6 --> P7["P7 Integration and docs"]
    P7 --> P8["P8+ Suggested folders"]
```

| Phase | Scope | Notebooks | Rough effort (Tier 3) | Grounding to query first |
| :---: | :--- | :---: | :---: | :--- |
| 0 | Scaffolding, environment, `learnkit`, linters | — | 1–2 days | `uv` and nbmake docs (Tier 2) |
| 1 | 01 EDA + 02 Supervised | 14 | 4–6 days | SKL Preprocessing, SKL Supervised, SKL Release Notes, BigQuery P1 |
| 2 | 03 Unsupervised + 04 Gradient Descent | 14 | 4–6 days | SKL Unsupervised, SKL Supervised, Building LLMs, BigQuery P1, Agent Platform P1; new G4 notebook |
| 3 | 05 Deep Learning + 06 Attention and Transformers | 15 | 6–8 days | Building LLMs, SKL Supervised, Agent Platform P1; G4 + G5 notebooks |
| 4 | 07 Tokenization + 08 Embeddings | 15 | 5–7 days | Google ADK + AI Engineering, Building LLMs, SKL Preprocessing, Spark ML, BigQuery P1, Agent Platform P1; G5 + G6 notebooks |
| 5 | 09 Reinforcement Learning | 8 | 4–6 days | Google ADK + AI Engineering, Agent Platform P1, BigQuery P1; G3 notebook |
| 6 | All nine ☁️ notebooks run for real | 9 (verified) | 2–3 days | Same as their folders |
| 7 | Integration, docs, registries, capstone briefs | — | 1–2 days | — |
| 8+ | Suggested folders, one per phase (A → B → C) | 6–7 each | 3–5 days each | Per folder ([§6](#6-suggested-additional-folders)) |

Effort assumes one engineer working with an AI coding agent and is recalibrated after Phase 1. The ☁️ notebook of each folder is **drafted** in its folder's phase and **executed** in Phase 6.

**Standard checks reused by every phase** (`pytest-xdist` is added to the `dev` group in Phase 0):

```bash
cd learning
# Execute notebooks headlessly on fresh kernels (☁️ notebooks are excluded here and verified in Phase 6)
FAST_MODE=1 uv run --all-groups pytest --nbmake --nbmake-timeout=900 -n 4 \
  --ignore-glob="*scale_on_gcp*" --durations=0 FOLDER [FOLDER ...]
# Structure, executed size (<= 2 MB), secrets, hard-coded model IDs, raises-exception tags, Agg backend in scripts
uv run python shared/tools/lint_notebooks.py FOLDER [FOLDER ...]
# Every relative link in READMEs and notebooks resolves
uv run python shared/tools/check_links.py FOLDER [FOLDER ...]
# Q17: each ⚡ notebook (tagged in notebook metadata; exactly three per folder) runs alone in a fresh clone with an empty .cache/
uv run python shared/tools/lint_notebooks.py --run-express-isolated FOLDER [FOLDER ...]
```

Cells that fail on purpose (💥 Break-it labs) carry nbmake's `raises-exception` tag so notebooks still run top to bottom; cells that need credentials or downloads too large for CI carry `skip-execution`.

### Phase 0 — Scaffolding, environment and `learnkit`

1. Run the SecureCoder `scan_dependencies` check for every package in the [§4](#4-repository-layout-and-environment) sketch plus `pytest-xdist`; replace anything flagged.
2. Create `pyproject.toml`, `.python-version` (3.12), `uv.lock`, `.env.example` (placeholders only) and `learning/.gitignore` (`.env`, `.cache/`, `checkpoints/`, `runs/`, `mlruns/`, `wandb/`, `lightning_logs/`, `*.pt`, `*.pth`, `*.ckpt`, `*.safetensors`, `*.gguf`, `*.faiss`).
3. Build `shared/learnkit/` (`seed`, `checks`, `data`, `plots`, `llm`, `meters`) with unit tests in `shared/tests/`. `llm()` supports `fixture`, `local` and `gemini` backends with an on-disk cache and reads the model name from `GEMINI_MODEL`.
4. Add `shared/tools/lint_notebooks.py`, `shared/tools/check_links.py` and `shared/templates/notebook_template.ipynb` (the anatomy in [§2](#2-the-learning-method-see-build-break-apply-scale)).
5. Create the nine core folder skeletons (README stub from the template, `challenges/solutions/`, `assets/`) and write the `learning/README.md` index.

**Phase 0 Test Plan**

```bash
cd learning
uv lock && uv sync --all-groups                                       # resolves with CPU-only torch wheels
uv run python -c "import sklearn, torch, gymnasium, tiktoken, faiss, trl, onnxruntime; print(sklearn.__version__, torch.__version__)"
uv run python -c "import torch; assert hasattr(torch.optim, 'Muon')"   # PyTorch >= 2.9 (Folder 04)
uv run pytest shared -q                                               # seed determinism, parity helpers, meters, llm fixture backend
uv run ruff check shared
uv run python shared/tools/lint_notebooks.py shared/templates           # the template itself passes the linter
git check-ignore -v .env .cache/x checkpoints/m.safetensors runs/x      # every path must be listed as ignored
git status -u --short                                                   # only intended files; no .env, caches or weights
```

✅ Pass when every command exits 0, `learnkit.llm(backend="fixture")` works offline without credentials, `.env.example` holds placeholders only, and the dependency scan has no unresolved findings.

### Phase 1 — Folders 01 (EDA) and 02 (Supervised Learning)

1. Query the Tier 1 notebooks listed in the phase table for every API a notebook uses; record the key facts in each folder README's grounding block.
2. Write both folder READMEs, notebooks 1–6 of each folder (with parity asserts and break-it labs), and draft each notebook 7 ☁️.
3. Write challenges, solutions and the mini-project briefs; record the synthetic LLM fixture used by the ticket-router notebook (02/06).
4. Calibrate `FAST_MODE` and print the measured CPU time in each header card.

**Phase 1 Test Plan** — the standard checks on `01-exploratory-data-analysis 02-supervised-learning`, plus these in-notebook assertions:

- 01/04: with Titanic's leaky `boat` / `body` columns the AUC is "too good" (≥ 0.95) and drops once they are removed.
- 01/06: the reference batch passes the data contract; the drifted batch fails with a readable report.
- 02/01–02: from-scratch kNN predictions are identical to `KNeighborsClassifier`; closed-form OLS/ridge coefficients match scikit-learn within `rtol=1e-5`; from-scratch logistic regression reaches a log-loss within `1e-3` of `LogisticRegression` at equal regularization.
- 02/03: from-scratch gradient boosting lowers training loss every round; HGB early stopping (`early_stopping=True`) uses the explicit validation set (`fit(X, y, X_val=..., y_val=...)`).
- 02/04: hand-written precision, recall, F1 and ROC-AUC equal `sklearn.metrics` within `1e-12`; the tuned threshold beats 0.5 on the stated cost matrix.
- 02/05: `KFold` scores exceed `GroupKFold` scores on the same-user leakage demo; every model comparison reports a bootstrap 95% CI.
- Every notebook finishes in ≤ 10 min (`--durations`), is ≤ 2 MB executed, and passes the linter and link checker.

### Phase 2 — Folders 03 (Unsupervised) and 04 (Gradient Descent)

1. Build the G4 NotebookLM (PyTorch / JAX) if it does not exist yet; query the Tier 1 notebooks listed in the phase table.
2. Write the READMEs, notebooks 1–6 of each folder, both ☁️ drafts, challenges and mini-project briefs.

**Phase 2 Test Plan** — the standard checks on `03-unsupervised-learning 04-gradient-descent`, plus:

- 03/01: from-scratch Lloyd's k-means started from the same centers as `KMeans(init=centers, n_init=1, algorithm="lloyd")` gives identical labels (ARI = 1.0) and inertia within `rtol=1e-6`.
- 03/02: from-scratch DBSCAN agrees with `DBSCAN` on every core point (ARI ≥ 0.99 overall; border points may differ); EM from the same initialization reaches a log-likelihood within `1e-3` of `GaussianMixture`.
- 03/03: from-scratch PCA explained-variance ratios match `PCA` within `1e-8`; components match up to sign.
- 04/03: autograd gradients match `torch.autograd` and finite differences within `1e-6` (float64) on randomized expression graphs.
- 04/04: from-scratch SGD with momentum, Adam and AdamW match `torch.optim` over 10 steps within `atol=1e-6` (float64); Muon matches `torch.optim.Muon` within a documented, looser tolerance (Newton–Schulz iterations may run in reduced precision).
- 04/04–05: two runs with the same seed produce identical loss curves.
- 04/06: each of the eight seeded bugs trips its diagnostic, and the fixed version trains.

### Phase 3 — Folders 05 (Deep Learning) and 06 (Attention and Transformers)

1. Build the G5 NotebookLM (Hugging Face) if it does not exist yet; query *Building LLMs* (Ultra-Scale Playbook) for every formula used; cross-check PyTorch APIs (`torch.export`, `torch.onnx`, SDPA) against the G4 notebook.
2. Write both READMEs, notebooks 1–6 (05) and 1–7 (06), both ☁️ drafts (05/07 and 06/08), challenges and mini-project briefs; keep the tiny GPT's `FAST_MODE` run ≤ 8 min and document the full 10–20 min run.
3. Run each ⚡ notebook (05/01, 05/02, 05/06, 06/02, 06/04, 06/07) alone from a fresh clone with an empty `.cache/` (quality gate Q17).

**Phase 3 Test Plan** — the standard checks on `05-deep-learning 06-attention-and-transformers`, plus:

- 05/01: manual backprop matches finite differences (relative error < `1e-5`) and `torch.autograd`; NumPy MLP test accuracy is within 2 percentage points of `MLPClassifier` on the same split.
- 05/02: starting from identical float64 weights, the PyTorch port reproduces the NumPy MLP's first 50 losses within `1e-8`.
- 05/05: the closed-form Gaussian KL term matches `torch.distributions.kl_divergence` within `1e-6`; the validation ELBO improves during training; the posterior-collapse break-it drives the mean KL term toward 0.
- 05/06: a resumed run reproduces the uninterrupted run's next 20 losses within `1e-6` (same seed, CPU, deterministic algorithms); ONNX Runtime outputs match PyTorch within `atol=1e-4`; the dynamic-shape export accepts batch sizes 1, 8 and 32, while the fixed-shape export rejects batch size 8.
- 06/02: from-scratch attention equals `F.scaled_dot_product_attention` with and without `is_causal=True` and with a padding mask (`atol=1e-5`, float32); from-scratch multi-head attention matches `nn.MultiheadAttention` after copying its weights.
- 06/03: the RoPE property test shows that attention scores between positions `m` and `n` depend only on `m − n` (within `1e-5`); a block without positional information is permutation-equivariant.
- 06/04: the parameter-count formula is within 5% of `sum(p.numel() for p in model.parameters())`; `FAST_MODE` validation loss is far below the character-unigram baseline computed in the notebook and no worse than the value recorded on the first green run (plus a tolerance); a safetensors save → load reproduces identical logits.
- 06/05: the online softmax equals `torch.softmax` within `1e-6`; tiled attention equals full attention within `1e-5`; GQA through `enable_gqa=True` equals MHA with explicitly repeated K/V heads.
- 06/06: with the load-balancing loss, the max-to-mean expert-load ratio stays below 2; without it, the router-collapse break-it pushes the ratio above 2.
- 06/07: calculator unit tests pass on hand-worked cases (e.g., 7B parameters × 16 bytes ≈ 112 GB for weights, gradients and AdamW states before activations; the per-token KV-cache size of a published GQA configuration); out-of-memory predictions are checked against measured RSS for two small configurations.

### Phase 4 — Folders 07 (Tokenization) and 08 (Embeddings)

1. Build the G6 NotebookLM (Gemini API); pre-download the small models used (`all-MiniLM-L6-v2`, a cross-encoder, optionally EmbeddingGemma) into `learning/.cache/` with a documented one-time step.
2. Write the READMEs, notebooks 1–6 (07) and 1–7 (08), both ☁️ drafts, challenges and mini-project briefs.

**Phase 4 Test Plan** — the standard checks on `07-tokenization 08-embeddings`, plus:

- 07/02: `decode(encode(s)) == s` for 1,000 random Unicode strings (ASCII, accents, CJK, emoji, combining marks, zero-width characters); with 0 merges the tokens equal the UTF-8 bytes; held-out bytes-per-token never decreases as merges are added.
- 07/03 and 07/06: the Hugging Face `tokenizers` BPE round-trips on the same strings; cross-tokenizer comparisons use bits-per-byte, never perplexity.
- 07/05: property tests show the context-budget calculator never exceeds the configured window and always reserves the output budget.
- 08/03: the from-scratch InfoNCE loss equals `F.cross_entropy(similarities / τ, arange(B))` within `1e-6`.
- 08/04: recall@k, MRR and nDCG match hand-worked examples (nDCG also matches `sklearn.metrics.ndcg_score`); brute-force top-k equals `NearestNeighbors(metric="cosine")`; hybrid (RRF) recall@5 ≥ BM25-only recall@5 on the labeled query set.
- 08/05: FAISS HNSW recall@10 ≥ 0.9 against brute force at the documented settings; the from-scratch IVF reaches recall@10 ≥ 0.95 at the largest `nprobe` swept; from-scratch PQ asymmetric distances equal exact distances to the PQ-reconstructed vectors within `1e-5`, and ADC recall@10 ≥ SDC recall@10 at the same code size; the unnormalized-cosine break-it shows a measurable recall drop.

### Phase 5 — Folder 09 (Reinforcement Learning)

1. Build the G3 NotebookLM; query it together with *Google ADK + AI Engineering* and Agent Platform P1 for post-training details.
2. Write the README, notebooks 1–7 and the notebook 8 ☁️ draft. TRL cells default to a CPU "smoke mode" (`max_steps=5`); full runs are documented as GPU-optional.

**Phase 5 Test Plan** — the standard checks on `09-reinforcement-learning`, plus:

- 09/01: on a well-separated arm set (`[0.30, 0.50, 0.70]`), Thompson sampling and UCB1 end with lower cumulative regret than ε-greedy (ε = 0.1), averaged over 20 seeds at T = 5,000; on the contextual routing task, LinUCB ends with lower cumulative regret than context-free UCB1 and never exceeds the cost budget.
- 09/02: value iteration and policy iteration yield the same policy; on non-slippery `FrozenLake-v1` it reaches the goal in 100% of evaluation episodes.
- 09/03: Q-learning reaches 100% success on non-slippery 4×4; on slippery 4×4 its success rate over 1,000 evaluation episodes is within 0.05 of the value-iteration policy (recomputed in the notebook).
- 09/04: the from-scratch DQN reaches a mean evaluation return ≥ 195 on `CartPole-v1` in `FAST_MODE` (seeded).
- 09/05: Stable-Baselines3 `PPO` with RL Zoo hyperparameters reaches a mean return ≥ 475 over 20 evaluation episodes on `CartPole-v1`.
- 09/06: the from-scratch DPO loss matches a hand-computed value on a two-pair batch; the implicit reward margin grows during training and held-out preference accuracy ends above 50%; the notebook also passes with no Folder 06 checkpoint cached (Q17 fallback).
- 09/07: GRPO advantages are zero-mean and unit-variance within each group (all-equal-reward groups get zero advantage); after GRPO, toy-task accuracy exceeds the SFT baseline (mean of 3 seeds); TRL `DPOTrainer` / `GRPOTrainer` smoke runs complete on CPU.

### Phase 6 — Cloud pass: the nine ☁️ notebooks

1. Use a **dedicated sandbox project** with a budget and alerts; authenticate with Application Default Credentials (`gcloud auth application-default login`); create `.env` from `.env.example` (never committed).
2. Each ☁️ notebook starts with a **pre-flight cell** (ADC check, required variables set and not placeholders, printed cost estimate, BigQuery dry run + `maximum_bytes_billed`, a `learning-folder` label on every resource) and ends with a **cleanup cell** that deletes — and then verifies the deletion of — everything it created.
3. Run each notebook top to bottom once; record bytes processed, tokens, wall time and estimated vs actual cost in the folder README; scrub real project IDs and service-account emails from committed outputs.

**Phase 6 Test Plan**

```bash
cd learning
uv run python shared/tools/lint_notebooks.py --cloud .   # pre-flight + cleanup cells, env-driven model IDs, maximum_bytes_billed, labels
# After each manual run in the sandbox project (replace NN and REGION):
bq ls --filter "labels.learning-folder:NN"                                        # expect: no datasets left behind
gcloud ai custom-jobs list --region=REGION --filter="labels.learning-folder=NN"   # expect: no running jobs
gcloud ai endpoints list --region=REGION                                          # expect: no deployed endpoints left
gcloud ai models list --region=REGION --filter="labels.learning-folder=NN"        # expect: no registered models left (05/07)
gcloud ai index-endpoints list --region=REGION                                    # expect: none left
```

✅ Pass when all nine ☁️ notebooks have run end to end once, the billing report filtered by label stays within the pre-flight estimates, no billable resources remain, and `git diff` shows no real project IDs, service-account emails or tokens.

### Phase 7 — Integration, documentation and grounding registry

1. Finalize `learning/README.md` (index, learning paths, time estimates) and add `learning/capstones/` (briefs + the shared rubric from [§7](#7-capstone-projects)).
2. Add `learning/` to the repository maps in the root [`README.md`](../README.md) and `AGENTS.md`, coordinating with any uncommitted edits there.
3. Update `.gemini/rules/02-grounding-and-notebooklm.md`: live scikit-learn IDs (G1) and registries for the notebooks built in [§8](#8-grounding-gaps-and-new-notebooklms-to-build).
4. Optional: a scheduled CI job that runs the Phase 1–5 suites weekly to catch API drift.

**Phase 7 Test Plan**

```bash
cd learning
FAST_MODE=1 uv run --all-groups pytest --nbmake --nbmake-timeout=900 -n 4 \
  --ignore-glob="*scale_on_gcp*" 01-* 02-* 03-* 04-* 05-* 06-* 07-* 08-* 09-*       # full core suite is green
uv run python shared/tools/check_links.py . ../README.md ../AGENTS.md                 # every relative link resolves
notebooklm ask "Which topics does this notebook cover?" -n NOTEBOOK_ID --json         # each new or updated registry ID answers with sources
cd .. && git status -u --short && git diff --staged                                   # AGENTS.md §4 pre-commit protocol
```

### Phase 8+ — Suggested folders (Priority A → B → C)

One folder per phase, in the order 10 → 11 → 12 → 13 → 14 → 16 (A), then 15 → 17 → 18 → 00 (B), then 19 → 20 (C), each following the same loop: ground → README → notebooks → ☁️ draft → tests → cloud pass → integration. The `nlp` dependency group (after its `scan_dependencies` check) arrives with Folder 10.

**Phase 8+ Test Plan (per suggested folder)** — the standard checks and the Phase 6 cloud checklist, plus folder-specific assertions such as:

- 10: from-scratch BM25 scores match `bm25s` (same variant, `k1`, `b` and tokenization) within `1e-6`, and from-scratch TF-IDF matches `TfidfVectorizer`; the redaction pipeline meets a recall target fixed before evaluation on the synthetic PII set, and no raw PII string from that set appears in any logged prompt.
- 11: from-scratch top-k / top-p filtering matches the `transformers` logits processors on fixed logits; KV-cached greedy generation emits exactly the same tokens as uncached generation.
- 13: every citation in a RAG answer refers to a retrieved chunk ID; answers abstain when retrieval scores fall below the threshold.
- 14: judge position-swap consistency and judge–human κ are reported before any judge score is used.
- 16: the agent loop respects its step budget, and confirmation-required tools never execute without approval (trajectory asserts).
- 17: greedy speculative decoding output is identical to the target model's greedy output; int8 quantization stays within a stated loss delta; the economics simulator reproduces a hand-worked cost-per-1M-tokens example.
- 18: the hardened toy agent passes the injection suite with zero successful exfiltrations.

---

## 10. Files Expected to Change

Only the first row is part of this change. Everything else is proposed for the phases in [§9](#9-phased-build-plan-with-per-phase-test-plans) and needs approval first.

| Path | Action | Phase | Purpose |
| :--- | :--- | :---: | :--- |
| [`learning/roadmap.md`](roadmap.md) | **Create** ✅ (this change, v2) | — | This proposal |
| [`learning/README.md`](README.md) | Modify (currently empty) | 0, 7 | Index grouped by learning track, learning paths (including the ⚡ express track), how to run |
| `learning/pyproject.toml`, `learning/uv.lock`, `learning/.python-version` | Create | 0 | One `uv` project with dependency groups and pinned versions |
| `learning/.env.example` | Create | 0 | Placeholders only (`GOOGLE_CLOUD_PROJECT=my-project-id`, `GEMINI_MODEL=…`, `EMBEDDING_MODEL=…`, `HF_TOKEN=hf_xxx`) |
| `learning/.gitignore` | Create | 0 | `.env`, `.cache/`, checkpoints, run logs, weights (`*.pt`, `*.safetensors`, `*.ckpt`, `*.gguf`) and `*.faiss` |
| `learning/shared/learnkit/*.py` | Create | 0 | `seed`, `checks`, `data`, `plots`, `llm` and `meters` helpers |
| `learning/shared/tests/` | Create | 0 | Unit tests for `learnkit` |
| `learning/shared/tools/lint_notebooks.py`, `check_links.py` | Create | 0 | Notebook linter (structure, size, secrets, model IDs, tags, three ⚡ notebooks per folder, isolated ⚡ runs for Q17) and relative-link checker |
| `learning/shared/templates/notebook_template.ipynb` | Create | 0 | The notebook anatomy from [§2](#2-the-learning-method-see-build-break-apply-scale) |
| `learning/shared/fixtures/` | Create | 1 | Recorded synthetic LLM responses for offline runs and CI |
| `learning/0N-*/README.md` (9 folders) | Create | 0 → 1–5 | Concept explainers (stub in Phase 0, completed in the folder's phase) |
| `learning/0N-*/NN_*.ipynb` (66 notebooks) | Create | 1–5 (☁️ run in 6) | The core curriculum |
| `learning/0N-*/challenges/` (+ `solutions/`) | Create | 1–5 | Exercises, mini-project briefs and reference solutions |
| `learning/0N-*/assets/` | Create | 1–5 | Small images and diagrams only |
| `learning/capstones/` | Create | 7 | Capstone briefs and the shared rubric ([§7](#7-capstone-projects)) |
| [`README.md`](../README.md) (root) | Modify | 7 | Add `learning/` to the repository map (has uncommitted local edits — coordinate) |
| `AGENTS.md` | Modify | 7 | Add `learning/` to §3 Repository Structure |
| `.gemini/rules/02-grounding-and-notebooklm.md` | Modify | 7 | Live scikit-learn IDs (G1) and registries for the new NotebookLMs (has uncommitted local edits — coordinate) |
| [`.gitignore`](../.gitignore) (root) | Modify (optional) | 0 | Only if repo-wide weight/checkpoint patterns are preferred over `learning/.gitignore` |
| `docs/url-manifests/*.json` | Create (git-ignored) | Before 2, 3, 4 and 5 | URL manifests for the new NotebookLMs ([§8](#8-grounding-gaps-and-new-notebooklms-to-build)) |
| `learning/00-math-for-ai/`, `learning/10-*/` … `learning/20-*/` | Create | 8+ | Suggested folders (82 notebooks) |

---

## 11. Quality Gates and Definition of Done

| # | Gate | Requirement | Verified by |
| :---: | :--- | :--- | :--- |
| Q1 | Fresh-kernel run | Runs top to bottom on a fresh kernel with no hidden state or manual steps | `pytest --nbmake` |
| Q2 | CPU budget | `FAST_MODE` ≤ 10 min on a Cloudtop CPU; full-mode time stated in the header card | `--durations=0` |
| Q3 | Reproducibility | `seed_everything(42)`; a re-run reproduces key numbers within stated tolerances; versions come from `uv.lock` | Two consecutive runs |
| Q4 | Parity | Every from-scratch build is checked against a library implementation | In-notebook `assert` / `np.testing` |
| Q5 | Break-it lab | At least one 💥 lab per notebook; intentionally failing cells are tagged `raises-exception` | Linter + nbmake |
| Q6 | Storytelling | Each code cell is followed by a markdown interpretation; baselines first; confidence intervals for comparisons; slice analysis where relevant | Review checklist |
| Q7 | Self-check | 3–5 questions and 2 challenges per notebook, with solutions in `challenges/solutions/` | Linter (section presence) |
| Q8 | Documentation links | Official documentation table in every folder README and in every notebook's 📚 Go deeper section | Linter + link checker |
| Q9 | Grounding | Each folder README has a Tier 1 / Tier 2 / Tier 3 grounding block | Review |
| Q10 | Secrets and config | No secrets, tokens, real project IDs or service-account emails; model IDs only from `.env` (`GEMINI_MODEL`, `EMBEDDING_MODEL`) | Linter regexes + SecureCoder scanner + `git diff --staged` |
| Q11 | Size | Executed notebook ≤ 2 MB; widget state stripped; images compressed | Linter |
| Q12 | Accessibility | Colorblind-safe palettes, labeled axes with units, titles; alt text for README images | Review |
| Q13 | Headless | Any `.py` script uses `matplotlib.use("Agg")`; nothing blocks on a GUI window | Linter |
| Q14 | Local UIs | Servers bind `127.0.0.1` on 8000–8999 (or 5173 / 8501) and print the URL; no `alert()`, `confirm()` or `prompt()` | Linter regex on HTML/JS + review |
| Q15 | Licensing | Dataset and model licenses documented; gated models (Gemma) are never downloaded without `HF_TOKEN` and license acceptance; Apache-2.0 fallbacks exist | Data and model cards |
| Q16 | Cloud hygiene (☁️ only) | Pre-flight cost estimate, dry runs, `maximum_bytes_billed`, resource labels, cleanup + verification cells | Phase 6 checklist |
| Q17 | ⚡ Standalone (express notebooks) | Each ⚡ notebook runs from a fresh clone with an empty `learning/.cache/` without any other notebook having run; missing artifacts are downloaded or rebuilt in-notebook. Non-⚡ notebooks may reuse cached artifacts from earlier notebooks but must rebuild them when missing, so parallel CI runs stay order-independent | `lint_notebooks.py --run-express-isolated` (each ⚡ notebook alone, in a fresh clone) |

**Definition of Done — per folder**

- [ ] README complete (template in [§2](#2-the-learning-method-see-build-break-apply-scale)) with the documentation-link table and grounding block.
- [ ] All notebooks pass Q1–Q15, the three ⚡ notebooks also pass Q17, and the ☁️ notebook also passes Q16 in a sandbox run.
- [ ] Mini-project brief, rubric and reference solution committed; challenge solutions present.
- [ ] A second person (or agent) completes the folder from a fresh clone using only the README, and their friction notes are resolved.
- [ ] `git status -u` shows no secrets, caches or weights, and the `AGENTS.md` §4 pre-commit protocol was followed.

---

## 12. Performance, Security, Cost and Scalability

| Area | Risk | Mitigation |
| :--- | :--- | :--- |
| **Performance** | Long notebook runtimes on a shared Cloudtop CPU | `FAST_MODE` subsampling, tiny models, cached datasets and a one-time pre-download step; parallel test runs capped (`-n 4`) with `OMP_NUM_THREADS` / `torch.set_num_threads` limited to avoid oversubscription |
| **Performance** | Memory pressure | Streaming `datasets`, float32 by default, explicit `del` + `gc.collect()`, FAISS demos ≤ 100k vectors, memory estimates printed before heavy cells (Folder 06 calculator) |
| **Performance** | Disk growth from models and datasets | `HF_HOME` and dataset caches under `learning/.cache/`, a cache report + cleanup helper in `learnkit.data`, a documented size budget |
| **Security** | Supply chain | SecureCoder `scan_dependencies` before adding any package; `uv.lock` pinning; the PyTorch CPU index marked `explicit = true`; `trust_remote_code=False` for Hugging Face models unless reviewed |
| **Security** | Unsafe deserialization | `torch.load(..., weights_only=True)` (the default since PyTorch 2.6) and safetensors for weights; skops instead of pickle for scikit-learn models; never unpickle untrusted files |
| **Security** | Secret leakage | `.env` (git-ignored) created from `.env.example`; ADC for GCP and no service-account keys; `HF_TOKEN` only from the environment; notebooks never print tokens; NotebookLM cookies stay outside the repo; the `AGENTS.md` §4 pre-commit protocol |
| **Security** | Data privacy | Public or synthetic datasets only; no PII sent to external APIs; Folder 01's PII scanner (or the Folder 10 redaction pipeline) runs before any API call on user-provided text; tenant-scoped semantic caches (Folder 08) |
| **Security** | Prompt-injection and agent labs | Toy tools without real side effects; no real credentials or shell access for agents; code execution only in sandboxes; destructive tools require confirmation |
| **Cost** | BigQuery scans and AI functions | Dry runs + `maximum_bytes_billed`, sampled tables, column pruning; `LIMIT` on AI functions (`AI.GENERATE` over N rows means roughly N model calls); cleanup cells drop datasets, models and vector indexes |
| **Cost** | Gemini API tokens | `count_tokens` before sending, response caching in `learnkit.llm()`, context caching, the Batch API for bulk jobs (about 50% cheaper), the cheapest adequate model via `GEMINI_MODEL` |
| **Cost** | Training, tuning and serving on GCP | Spot VMs, budgets + alerts, idle shutdown, immediate undeploy of endpoints (deployed endpoints keep billing while idle), labels for cost attribution |
| **Scalability** | Maintaining ≈ 148 notebooks | Shared `learnkit`, one notebook template, the linter and one `uv` project; a quarterly API-drift refresh with a "last verified" date in each README |
| **Scalability** | CI duration | Per-folder test groups, `pytest-xdist`, `FAST_MODE` and recorded LLM fixtures (no network in CI) |
| **Scalability** | Repository size | Executed outputs ≤ 2 MB per notebook; weights and datasets never committed (GCS or the Hugging Face Hub for large artifacts) |
| **Scalability** | From laptop to production | Every folder's ☁️ notebook shows the managed equivalent (BigQuery, Gemini API, Agent Platform), so the scaling path is explicit rather than implied |

---

## 13. Limitations and Alternative Implementations

**Known limitations**

1. **Breadth vs maintenance.** 66 core + 82 suggested notebooks (≈ 148) is a large surface, and the APIs underneath (Gemini model names, TRL trainer arguments, scikit-learn deprecations, Agent Platform product names) drift. Mitigated by env-driven model IDs, a pinned `uv.lock`, the linter and quarterly refreshes.
2. **CPU ceilings.** LLM RL (GRPO on real models), QLoRA (GPU + `bitsandbytes`), fused attention kernels and serving engines such as vLLM run only as CPU smoke tests or in ☁️ notebooks; toy-scale results illustrate mechanisms but do not transfer quantitatively.
3. **Gated models and licenses.** Gemma requires license acceptance and an `HF_TOKEN`; Apache-2.0 fallbacks (e.g., SmolLM2) keep every notebook runnable without one.
4. **Grounding gaps.** RL, PyTorch/JAX and Hugging Face material stays Tier 2 until the [§8](#8-grounding-gaps-and-new-notebooklms-to-build) NotebookLMs exist; SmolLM3-specific claims are Tier 2 only.
5. **Cloud constraints.** ☁️ notebooks need a billing-enabled project, quota (GPUs, regions) and sometimes preview features, and they cannot run in CI.
6. **Toy data vs reality.** Synthetic support logs and small corpora are cleaner than production data; the "inject messiness" labs in Folders 01 and 19 only partly compensate.
7. **Notebook review friction.** `.ipynb` diffs are noisy; small focused notebooks, nbmake and the linter help (alternative E below removes the problem).
8. **Learner variance.** Math backgrounds differ widely; Folder 00 is optional, and every notebook starts with intuition before notation.

**Alternative implementation suggestions**

| Alternative | Pros | Cons |
| :--- | :--- | :--- |
| **A. Lean core** — 4 notebooks per folder (build from scratch · library + break-it · AI-engineering application · ☁️) — ✅ **adopted in v2 as the ⚡ express path**, marked inside the full folders instead of replacing them | ≈ 36 core notebooks (27 ⚡ + 9 ☁️); faster to finish; the same arc the second review proposed | As a *replacement* it loses depth (fewer break-it labs; calibration, ANN indexes and LLM RL get compressed) — which is why v2 keeps the full sequences alongside it |
| **B. Project-based spine** — one evolving product (e.g., the Support Copilot) threaded through every folder | High motivation; realistic integration; portfolio-ready | Tight coupling across folders; harder to study one concept in isolation; refactors ripple through everything |
| **C. `demo.py` + `.ipynb` pairs** (the [`workshops/machine-learning/`](../workshops/machine-learning/) style) | Testable, diff-friendly scripts; simple CI; code reusable in production | Duplication between script and notebook; less exploratory feel |
| **D. JAX-first** (Flax NNX + Optax, Tunix for post-training) | Functional style makes gradients and optimizer state explicit; natural TPU path | Smaller ecosystem for SB3, TRL and sentence-transformers; steeper learning curve |
| **E. marimo or Jupytext-paired notebooks** | Plain `.py` storage with clean diffs; reactive execution without hidden state | Less familiar; widget and Colab / Workbench compatibility differences |
| **F. Cloud-first runtimes** (Colab Enterprise or Workbench GPUs for every notebook) | Larger models, faster runs, closer to production | Ongoing cost; credentials needed from day one; contradicts decision A4 |

**Recommendation:** keep the A1–A8 design — full 6–8-notebook folders for depth, three ⚡ notebooks per folder as the fast lane (alternative A, adopted in v2), and the vendor-neutral core + ☁️ split for cloud skills. Revisit alternative E (marimo / Jupytext) if notebook diffs become a review bottleneck after Phase 1, and alternative B (a project spine) for the capstones only.

---

## 14. Reference Library

Official documentation first, then build-from-scratch and visual resources, then the papers behind each idea. Google Cloud links point to the same documentation sets that back the Tier 1 NotebookLMs.

### General and cross-cutting

- Chip Huyen, *AI Engineering* (O'Reilly, 2025) and its companion repository [chiphuyen/aie-book](https://github.com/chiphuyen/aie-book)
- [Hugging Face LLM Course](https://huggingface.co/learn/llm-course) · Andrej Karpathy, [*Neural Networks: Zero to Hero*](https://karpathy.ai/zero-to-hero.html)
- [Gemini API cookbook](https://github.com/google-gemini/cookbook) · [Google Cloud generative AI samples](https://github.com/GoogleCloudPlatform/generative-ai)
- Tooling: [`uv` dependency groups](https://docs.astral.sh/uv/concepts/projects/dependencies/#dependency-groups) · [PyTorch with `uv`](https://docs.astral.sh/uv/guides/integration/pytorch/) · [nbmake](https://github.com/treebeardtech/nbmake)

### Core folders

- **01 EDA** — [scikit-learn User Guide](https://scikit-learn.org/stable/user_guide.html) · [skrub](https://skrub-data.org) · [pandera](https://pandera.readthedocs.io) · [BigQuery DataFrames](https://docs.cloud.google.com/bigquery/docs/bigquery-dataframes-introduction) · [`ML.DESCRIBE_DATA`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-describe-data) · [`AI.KEY_DRIVERS`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-key-drivers) · Papers: [Datasheets for Datasets](https://arxiv.org/abs/1803.09010), [FineWeb](https://arxiv.org/abs/2406.17557)
- **02 Supervised Learning** — [scikit-learn supervised learning](https://scikit-learn.org/stable/supervised_learning.html) · [release history](https://scikit-learn.org/stable/whats_new.html) · scikit-learn [permutation importance](https://scikit-learn.org/stable/modules/permutation_importance.html) and [partial dependence](https://scikit-learn.org/stable/modules/partial_dependence.html) · [BigQuery ML introduction](https://docs.cloud.google.com/bigquery/docs/bqml-introduction) · [`ML.EVALUATE`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-evaluate) · [`AI.CLASSIFY`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-classify) · Book: [*An Introduction to Statistical Learning*](https://www.statlearning.com)
- **03 Unsupervised Learning** — scikit-learn [clustering](https://scikit-learn.org/stable/modules/clustering.html), [decomposition](https://scikit-learn.org/stable/modules/decomposition.html) and [outlier detection](https://scikit-learn.org/stable/modules/outlier_detection.html) · [UMAP](https://umap-learn.readthedocs.io) · [datasketch](https://ekzhu.com/datasketch/) · [*How to Use t-SNE Effectively*](https://distill.pub/2016/misread-tsne/) · Paper: [UMAP](https://arxiv.org/abs/1802.03426)
- **04 Gradient Descent** — [micrograd](https://github.com/karpathy/micrograd) · PyTorch [`torch.optim`](https://docs.pytorch.org/docs/stable/optim.html) and [autograd mechanics](https://docs.pytorch.org/docs/stable/notes/autograd.html) · [Optax](https://optax.readthedocs.io) · [Muon](https://kellerjordan.github.io/posts/muon/) · BQML [`CREATE MODEL` for linear and logistic regression](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-glm) · [Agent Platform hyperparameter tuning](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/training/hyperparameter-tuning-overview) · Papers: [Adam](https://arxiv.org/abs/1412.6980), [AdamW](https://arxiv.org/abs/1711.05101)
- **05 Deep Learning** — [PyTorch docs](https://docs.pytorch.org/docs/stable/) and [tutorials](https://docs.pytorch.org/tutorials/) · [`torch.export`](https://docs.pytorch.org/docs/stable/export.html) · [ONNX Runtime](https://onnxruntime.ai) · [Flax NNX](https://flax.readthedocs.io) · [Keras 3](https://keras.io) · [makemore](https://github.com/karpathy/makemore) · Agent Platform [custom training](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/training/overview), [prebuilt training containers](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/training/pre-built-containers), [managed TensorBoard](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/experiments/tensorboard-introduction), [Model Registry](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/model-registry/introduction), [importing models](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/model-registry/import-model), [prebuilt prediction containers](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/predictions/pre-built-containers), [online predictions](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/predictions/get-online-predictions), [batch predictions](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/predictions/get-batch-predictions) and [undeploying models](https://docs.cloud.google.com/gemini-enterprise-agent-platform/machine-learning/predictions/undeploy-model) · Papers: [ResNet](https://arxiv.org/abs/1512.03385), [VAE](https://arxiv.org/abs/1312.6114)
- **06 Attention and Transformers** — [nanoGPT](https://github.com/karpathy/nanoGPT) · [*The Annotated Transformer*](https://nlp.seas.harvard.edu/annotated-transformer/) · [*The Illustrated Transformer*](https://jalammar.github.io/illustrated-transformer/) · [Transformer Explainer](https://poloclub.github.io/transformer-explainer/) · [LLM Visualization](https://bbycroft.net/llm) · [The Ultra-Scale Playbook](https://huggingface.co/spaces/nanotron/ultrascale-playbook) · Papers: [Attention Is All You Need](https://arxiv.org/abs/1706.03762), [RoPE](https://arxiv.org/abs/2104.09864), [GQA](https://arxiv.org/abs/2305.13245), [online softmax](https://arxiv.org/abs/1805.02867), [FlashAttention](https://arxiv.org/abs/2205.14135), [sparsely-gated MoE](https://arxiv.org/abs/1701.06538), [Switch Transformers](https://arxiv.org/abs/2101.03961), [Mixtral](https://arxiv.org/abs/2401.04088), [scaling laws](https://arxiv.org/abs/2001.08361), [Chinchilla](https://arxiv.org/abs/2203.15556)
- **07 Tokenization** — [minbpe](https://github.com/karpathy/minbpe) · [tiktoken](https://github.com/openai/tiktoken) · [Hugging Face Tokenizers](https://huggingface.co/docs/tokenizers) · [SentencePiece](https://github.com/google/sentencepiece) · Gemini [token counting](https://ai.google.dev/gemini-api/docs/tokens) and [context caching](https://ai.google.dev/gemini-api/docs/caching) · Papers: [BPE for NMT](https://arxiv.org/abs/1508.07909), [SentencePiece](https://arxiv.org/abs/1808.06226), [Unigram LM](https://arxiv.org/abs/1804.10959), [*Fishing for Magikarp* (under-trained tokens)](https://arxiv.org/abs/2405.05417)
- **08 Embeddings** — [Sentence Transformers](https://sbert.net) · [EmbeddingGemma](https://ai.google.dev/gemma/docs/embeddinggemma) · [MTEB leaderboard](https://huggingface.co/spaces/mteb/leaderboard) · [FAISS wiki](https://github.com/facebookresearch/faiss/wiki) · [Gemini embeddings](https://ai.google.dev/gemini-api/docs/embeddings) · BigQuery [vector search](https://docs.cloud.google.com/bigquery/docs/vector-search-intro), [vector indexes](https://docs.cloud.google.com/bigquery/docs/vector-index-intro) and [`ML.GENERATE_EMBEDDING`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-generate-embedding) · [Agent Platform Vector Search 2.0 / Agent Retrieval](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search-2/overview) · Papers: [word2vec](https://arxiv.org/abs/1301.3781), [negative sampling](https://arxiv.org/abs/1310.4546), [Sentence-BERT](https://arxiv.org/abs/1908.10084), [Matryoshka embeddings](https://arxiv.org/abs/2205.13147), [HNSW](https://arxiv.org/abs/1603.09320), Reciprocal Rank Fusion (Cormack et al., SIGIR 2009), product quantization (Jégou et al., IEEE TPAMI 2011)
- **09 Reinforcement Learning** — [Gymnasium](https://gymnasium.farama.org) · [Stable-Baselines3](https://stable-baselines3.readthedocs.io) · [RL Baselines3 Zoo](https://github.com/DLR-RM/rl-baselines3-zoo) · [Hugging Face Deep RL Course](https://huggingface.co/learn/deep-rl-course) · Sutton & Barto, [*Reinforcement Learning: An Introduction*](http://incompleteideas.net/book/the-book-2nd.html) · [OpenAI Spinning Up](https://spinningup.openai.com) · [TRL](https://huggingface.co/docs/trl) · [PEFT](https://huggingface.co/docs/peft) · [Tunix](https://github.com/google/tunix) · Agent Platform [tuning](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/tune-models), [preference tuning](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/tuning/preference-tuning) and [reinforcement tuning](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/tuning/reinforcement-tuning) · Papers: [LinUCB](https://arxiv.org/abs/1003.0146), [DQN](https://arxiv.org/abs/1312.5602), [PPO](https://arxiv.org/abs/1707.06347), [InstructGPT](https://arxiv.org/abs/2203.02155), [DPO](https://arxiv.org/abs/2305.18290), [DeepSeekMath (GRPO)](https://arxiv.org/abs/2402.03300), [Tülu 3 (RLVR)](https://arxiv.org/abs/2411.15124)

### Suggested folders

- **00 Math for AI** — [*Mathematics for Machine Learning*](https://mml-book.github.io) · [3Blue1Brown](https://www.3blue1brown.com) · [Seeing Theory](https://seeing-theory.brown.edu)
- **10 NLP Foundations** — Jurafsky & Martin, [*Speech and Language Processing* (3rd ed. draft)](https://web.stanford.edu/~jurafsky/slp3/) · Hugging Face [token classification](https://huggingface.co/docs/transformers/tasks/token_classification) · [seqeval](https://github.com/chakki-works/seqeval) · [bm25s](https://github.com/xhluca/bm25s) · [SetFit](https://github.com/huggingface/setfit) · [GLiNER](https://github.com/urchade/GLiNER) · [Microsoft Presidio](https://microsoft.github.io/presidio/) · BigQuery [`ML.UNDERSTAND_TEXT`](https://docs.cloud.google.com/bigquery/docs/understand-text), [`ML.TRANSLATE`](https://docs.cloud.google.com/bigquery/docs/translate-text), [`ML.PROCESS_DOCUMENT`](https://docs.cloud.google.com/bigquery/docs/process-document) and [`AI.GENERATE_TABLE`](https://docs.cloud.google.com/bigquery/docs/generate-table) · Papers: [BERT](https://arxiv.org/abs/1810.04805), [DistilBERT](https://arxiv.org/abs/1910.01108), [ModernBERT](https://arxiv.org/abs/2412.13663), [SetFit](https://arxiv.org/abs/2209.11055), [GLiNER](https://arxiv.org/abs/2311.08526), Okapi BM25 (Robertson & Zaragoza, *The Probabilistic Relevance Framework: BM25 and Beyond*, 2009)
- **11 LLM Internals** — Hugging Face [generation strategies](https://huggingface.co/docs/transformers/generation_strategies) and [KV cache](https://huggingface.co/docs/transformers/kv_cache) · Paper: [*Lost in the Middle*](https://arxiv.org/abs/2307.03172)
- **12 Prompt and Context Engineering** — Gemini [prompting strategies](https://ai.google.dev/gemini-api/docs/prompting-strategies), [function calling](https://ai.google.dev/gemini-api/docs/function-calling) and [structured output](https://ai.google.dev/gemini-api/docs/structured-output) · [Agent Platform prompt optimizer](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/prompts/prompt-optimizer) · Paper: [GEPA](https://arxiv.org/abs/2507.19457)
- **13 RAG** — [RAG Engine overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/rag-engine/rag-overview) · [BigQuery generative AI overview](https://docs.cloud.google.com/bigquery/docs/generative-ai-overview) · [`AI.GENERATE`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate) · Papers: [RAG](https://arxiv.org/abs/2005.11401), [HyDE](https://arxiv.org/abs/2212.10496), [GraphRAG](https://arxiv.org/abs/2404.16130)
- **14 Evaluation** — [Gen AI evaluation overview](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/evaluation-overview) · [agent evaluation](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/evaluation-agents) · [ADK evaluation](https://google.github.io/adk-docs/evaluate/) · Paper: [*Judging LLM-as-a-Judge*](https://arxiv.org/abs/2306.05685)
- **15 Fine-tuning** — [Model Garden LoRA/QLoRA](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/model-garden/lora-qlora) · [Smol Training Playbook](https://huggingface.co/spaces/HuggingFaceTB/smol-training-playbook) · [nanochat](https://github.com/karpathy/nanochat) · Papers: [LoRA](https://arxiv.org/abs/2106.09685), [QLoRA](https://arxiv.org/abs/2305.14314), [knowledge distillation](https://arxiv.org/abs/1503.02531)
- **16 Agents and Tool Use** — [Google ADK docs](https://google.github.io/adk-docs/) · [MCP specification](https://modelcontextprotocol.io/specification) · [A2A protocol](https://a2a-protocol.org) · [Agent Runtime](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime) · [Memory Bank](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/memory-bank) · [Sessions](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sessions) · [Sandbox](https://docs.cloud.google.com/gemini-enterprise-agent-platform/scale/sandbox) · Paper: [ReAct](https://arxiv.org/abs/2210.03629)
- **17 Inference and Serving** — [llama.cpp](https://github.com/ggml-org/llama.cpp) · [Ollama](https://ollama.com) · [Agent Platform prebuilt serving containers](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/open-models/use-prebuilt-containers) · [*Making Deep Learning Go Brrrr From First Principles*](https://horace.io/brrr_intro.html) · [*How to Scale Your Model*](https://jax-ml.github.io/scaling-book/) · Papers: [vLLM / PagedAttention](https://arxiv.org/abs/2309.06180), [speculative decoding](https://arxiv.org/abs/2211.17192), [LLM.int8()](https://arxiv.org/abs/2208.07339)
- **18 Guardrails, Security and LLMOps** — [OWASP Top 10 for LLM Applications](https://genai.owasp.org/llm-top-10/) · [OpenTelemetry GenAI semantic conventions](https://opentelemetry.io/docs/specs/semconv/gen-ai/) · Model Armor [overview](https://docs.cloud.google.com/model-armor/overview), [sanitizing prompts and responses](https://docs.cloud.google.com/model-armor/sanitize-prompts-responses) and [floor settings](https://docs.cloud.google.com/model-armor/configure-floor-settings) · [Agent Platform traces](https://docs.cloud.google.com/gemini-enterprise-agent-platform/optimize/observability/traces) · Paper: [indirect prompt injection](https://arxiv.org/abs/2302.12173)
- **19 Dataset Engineering** — [FineWeb blog post](https://huggingface.co/spaces/HuggingFaceFW/blogpost-fineweb-v1) · Papers: [Self-Instruct](https://arxiv.org/abs/2212.10560), [Model Cards](https://arxiv.org/abs/1810.03993)
- **20 Multimodal AI** — [Gemini API docs](https://ai.google.dev/gemini-api/docs) (image, video, audio and document understanding) · Papers: [ViT](https://arxiv.org/abs/2010.11929), [CLIP](https://arxiv.org/abs/2103.00020), [LLaVA](https://arxiv.org/abs/2304.08485)

---

*Links compiled on 2026-10-17 from NotebookLM sources, official documentation and web search. Every v1 link is retained; the 40 links added in v2 were verified the same day (web search, and Google Cloud URLs against the local manifests in `docs/url-manifests/`). The Phase 7 link checker (quality gate Q8) re-validates them, and each folder README carries its own "last verified" date.*
