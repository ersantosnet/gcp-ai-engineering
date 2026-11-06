# 08 · Embeddings

> **Core question:** *How do we represent meaning as dense geometric vectors so that "similar" becomes "close" — and how do we search millions of them with sub-millisecond latency and high precision?*

**Status:** ✅ Complete — 8 notebooks (three ⚡ express, one ☁️) · last verified 2026-10-19 · [roadmap §5](../roadmap.md#folder-08-embeddings)

> [!WARNING]
> **NotebookLM Grounding Unavailable (partial):** new NotebookLM queries could not be run while this folder
> was built (the NotebookLM CLI could not authenticate). Tier 1 facts below come from answers fetched during
> planning; everything else falls back to Tier 2 (official documentation and papers, linked inline) and
> Tier 3 (pre-training memory, checked by executable assertions in the notebooks). Run `notebooklm login`
> to restore Tier 1 grounding.

## The idea in 60 seconds

Early natural language processing represented words as **one-hot vectors** (sparse vectors with a single 1 and tens of thousands of zeros). In one-hot space, every pair of words is strictly orthogonal: the dot product between `"car"` and `"automobile"` is zero, and word order is lost in bag-of-words counting.

**Embeddings** solve this by mapping words, sentences, code, and multimodal entities into continuous, dense vector spaces ($\mathbb{R}^d$, typically $d \in [64, 3072]$) based on the distributional hypothesis: *words that appear in similar contexts have similar meanings*.

1. **Static Distributional Semantics:** Co-occurrence matrices factored via shifted Positive Pointwise Mutual Information (**SPPMI**) and **TruncatedSVD**, or trained via Skip-Gram with Negative Sampling (**SGNS**), produce word vectors where geometric proximity reflects semantic similarity and vector offsets mirror linguistic analogies.
2. **Contextual Encoders:** Transformer encoders produce context-sensitive token embeddings (resolving homographs like `"river bank"` vs `"investment bank"`) and pool them into sentence representations via contrastive training (**InfoNCE** / Multiple Negatives Ranking Loss).
3. **Matryoshka Representation Learning (MRL):** Modern embedding models train nested sub-vectors (e.g. 128, 256, 768, 3072 dimensions) within a single model, enabling up to 75% vector storage savings with minimal retrieval quality degradation.
4. **Hybrid Search:** Dense vector search captures broad semantic paraphrases, while sparse lexical retrieval (**BM25**) guarantees exact matching for SKU numbers, error codes, and identifiers. Combining them via **Reciprocal Rank Fusion (RRF, $k=60$)** and a second-stage **Cross-Encoder reranker** delivers state-of-the-art information retrieval.
5. **Approximate Nearest Neighbors (ANN):** Beyond a few thousand documents, exact brute-force search ($O(N \cdot d)$) is too slow. Vector indexes trade tiny fractions of recall for exponential latency and memory savings using Inverted Files (**IVF**), Product Quantization (**PQ** with Asymmetric Distance Computation), and Hierarchical Navigable Small World (**HNSW**) graphs.
6. **Cloud Scale on GCP:** In enterprise production, embeddings scale across Gemini Multimodal Embeddings (`gemini-embedding-001` / `gemini-embedding-2`), BigQuery SQL Vector Search (`AI.GENERATE_EMBEDDING`, `CREATE VECTOR INDEX`, `VECTOR_SEARCH`), and Gemini Enterprise Agent Platform Retrieval.

## Concept map

```mermaid
flowchart LR
    A["01 ⚡ From One-Hot to Dense Vectors<br/>(Co-occurrence, Shifted PPMI, SVD, Metric Parity)"] --> B["02 Word2Vec from Scratch<br/>(PyTorch SGNS, Negative Sampling, Levy-Goldberg)"]
    B --> C["03 ⚡ Contextual & Sentence Embeddings<br/>(MiniLM, InfoNCE, Matryoshka MRL, Disambiguation)"]
    C --> D["04 ⚡ Semantic Search from Scratch<br/>(IR Metrics, BM25, RRF Hybrid Search, Cross-Encoder)"]
    D --> E["05 Vector Indexes & ANN<br/>(LSH, IVF coarse quantizer, PQ with ADC, Faiss HNSW)"]
    E --> F["06 Embeddings for AI Engineers<br/>(Semantic Router, Tenant Cache, MinHash vs Dense, Procrustes)"]
    F --> G["07 Fine-Tune an Embedding Model<br/>(Domain InfoNCE, Hard-Negative Mining, Leakage Trap)"]
    G --> H["08 ☁️ Scale on GCP Embeddings & Vector Search<br/>(Gemini Embeddings, BigQuery VECTOR_SEARCH, Agent Retrieval)"]
    D --> I["🎯 Mini-Project: 'Ask This Repo' Retrieval Engine<br/>(Dual-Index AST Code + Docs, RRF, Cross-Encoder Reranker)"]
    E --> I
```

## Why an AI engineer cares

1. **Retrieval-Augmented Generation (RAG) is only as good as its retrieval layer.**
   - If an embedding model fails to place the relevant context chunk in the top-$k$ candidates, an LLM generator will hallucinate or fail, regardless of model size or prompt engineering.
2. **Hybrid search (Dense + BM25) is mandatory for production systems.**
   - Dense embeddings fail on exact keywords, function names, SKU codes, and configuration flags (e.g. `--browser-cookies`, `PORT 8085`).
   - BM25 fails on synonyms and semantic paraphrases. Combining both with Reciprocal Rank Fusion ($k=60$) guarantees robustness across both query regimes.
3. **Cross-Encoders rescue multi-candidate precision.**
   - Bi-encoders encode queries and documents independently for fast sub-millisecond retrieval.
   - Cross-encoders feed $(q, d)$ joint token pairs through full cross-attention layers, computing precise relevance scores that push the true answer to Rank 1.
4. **Matryoshka Representation Learning (MRL) slashes cloud vector storage bills.**
   - Storing 3,072-dimensional float32 vectors for 10 million documents requires 122 GB of RAM in memory-resident indexes. Truncating with MRL to 768 dimensions cuts storage by 75% to 30 GB with less than a 1% drop in MTEB retrieval recall.
5. **Vector spaces across models are strictly incompatible.**
   - Embeddings from `all-MiniLM-L6-v2` and `BAAI/bge-small-en-v1.5` both have 384 dimensions, but their cosine similarity is near zero.
   - Upgrading embedding models requires either a complete re-embedding pipeline or an orthogonal Procrustes alignment bridge for zero-downtime migrations.
6. **Semantic caches require strict tenant isolation.**
   - Shared semantic caches without tenant-scoped keys expose confidential responses across user boundaries, creating severe data leakage vulnerabilities.

## Express Track vs Full Track

- **⚡ Express Track (Notebooks 01 → 03 → 04, ~2.5 hours):** Master the foundation of distributional vectors from PPMI-SVD, contextual embeddings and InfoNCE contrastive loss, and end-to-end hybrid semantic search with RRF and cross-encoder reranking.
- **Full Track (Notebooks 01–08 + Mini-Project, ~7 hours):** Complete mastery including PyTorch SGNS training, Faiss HNSW / IVF / Product Quantization, semantic routing, tenant-isolated caching, domain contrastive fine-tuning, and enterprise Google Cloud BigQuery & Gemini vector search.

## Notebooks

| # | Notebook | What you build | ⏱️ Time | FAST_MODE CPU run | Prerequisites |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 ⚡ | [`01_from_one_hot_to_dense_vectors.ipynb`](01_from_one_hot_to_dense_vectors.ipynb) | Limits of one-hot sparse representations; word co-occurrence matrix; shifted Positive Pointwise Mutual Information ($\text{SPPMI}_k = \max(\text{PMI} - \log k, 0)$); TruncatedSVD dense embeddings; proof that Euclidean distance ranking on L2-normalized vectors is identical to cosine similarity ranking; raw-count stop-word dominance break-it | 45 min | ≈ 20 s | Python, basic linear algebra |
| 2 | [`02_word2vec_from_scratch.ipynb`](02_word2vec_from_scratch.ipynb) | PyTorch Skip-Gram with Negative Sampling (SGNS); unigram$^{0.75}$ negative sampler; frequent-word subsampling; Levy & Goldberg (2014) implicit shifted-PMI factorization verification; representation collapse proof when negative sampling is omitted; optional Spark ML Word2Vec comparison | 60 min | ≈ 45 s | Notebook 01, PyTorch nn.Module |
| 3 ⚡ | [`03_contextual_and_sentence_embeddings.ipynb`](03_contextual_and_sentence_embeddings.ipynb) | Static vs contextual embeddings; token disambiguation for `"bank"` with `all-MiniLM-L6-v2`; CLS vs mean pooling; **InfoNCE contrastive loss from scratch** verified against `F.cross_entropy`; Matryoshka Representation Learning (MRL) prefix-dimension loss and mandatory L2-renormalization; cross-model vector space incompatibility proof | 60 min | ≈ 35 s | Notebooks 01 & 02 |
| 4 ⚡ | [`04_semantic_search_from_scratch.ipynb`](04_semantic_search_from_scratch.ipynb) | "Search This Repo": chunk Markdown documentation; compute Recall@k, MRR@k, and nDCG@k from scratch verified against `sklearn.metrics.ndcg_score`; brute-force cosine search verified against `NearestNeighbors(metric="cosine")`; BM25 baseline with `bm25s`; **hybrid search with Reciprocal Rank Fusion ($k=60$)**; two-stage `CrossEncoder` reranking; error analysis by query type | 60 min | ≈ 40 s | Notebooks 01 & 03 |
| 5 | [`05_vector_indexes_and_ann.ipynb`](05_vector_indexes_and_ann.ipynb) | Why brute force fails at scale ($O(N \cdot d)$); random-hyperplane LSH and IVF coarse quantizer (k-means Voronoi cells) from scratch; Product Quantization (PQ) with Asymmetric Distance Computation (ADC) matching reconstructed Euclidean distance within $10^{-5}$; ADC vs SDC recall proof; Faiss `IndexHNSWFlat` and `IndexIVFPQ`; pre-filtering vs post-filtering | 60 min | ≈ 45 s | Notebooks 03 & 04 |
| 6 | [`06_embeddings_for_ai_engineers.ipynb`](06_embeddings_for_ai_engineers.ipynb) | Semantic prompt router with confidence fallback; tenant-isolated semantic cache preventing cross-tenant data leakage; MinHash LSH (`datasketch`) syntactic deduplication vs dense semantic paraphrase detection; zero-shot text classification; FineWeb-Edu-style linear quality classifier on frozen embeddings; Procrustes orthogonal space alignment (`scipy.linalg.orthogonal_procrustes`) for zero-downtime migration | 60 min | ≈ 40 s | Notebooks 03 & 04 |
| 7 | [`07_fine_tune_an_embedding_model.ipynb`](07_fine_tune_an_embedding_model.ipynb) | Contrastive domain adaptation on repository documentation chunks; hard-negative mining; InfoNCE / MultipleNegativesRankingLoss training; held-out Recall@5 and MRR@10 evaluation; the catastrophic train/test query leakage trap | 60 min | ≈ 50 s | Notebooks 03 & 04 |
| 8 ☁️ | [`08_scale_on_gcp_embeddings_and_vector_search.ipynb`](08_scale_on_gcp_embeddings_and_vector_search.ipynb) | Enterprise Google Cloud embeddings and vector retrieval: **Gemini embeddings** (`gemini-embedding-001` with `task_type` vs `gemini-embedding-2` multimodal prefixes; Matryoshka dimensions 768/1536/3072; Batch API at 50% discount); **BigQuery Vector Search** (`AI.GENERATE_EMBEDDING`, `CREATE VECTOR INDEX` with `IVF` / ScaNN `TREE_AH`, `VECTOR_SEARCH` with recall against brute force, autonomous `AI.EMBED` + `AI.SEARCH`); **Gemini Enterprise Agent Platform** Agent Retrieval (hybrid search + RRF, RAG Engine chunking, ranking API rerankers); **Spark ML** `Word2Vec` + `BucketedRandomProjectionLSH` | 45 min | not run in CI (cloud) | GCP billing-enabled project |

**🎯 Mini-project — "Ask This Repo" retrieval engine:** Ingest both Markdown documentation (21 READMEs) and Python source code (32 files) using structure-aware chunking (Markdown headers and Python AST functions/classes). Build a dual-index hybrid retrieval engine (`bm25s` + Faiss MiniLM dense) fused with Reciprocal Rank Fusion ($k=60$) and reranked with `CrossEncoder("cross-encoder/ms-marco-MiniLM-L6-v2")`. Benchmark Recall@5, MRR@10, and nDCG@10 with bootstrap 95% confidence intervals and profile p50/p95 query latency, saving diagnostic visualizations to `.cache/artifacts/08/mini_project_ask_this_repo.png`. Full brief and grading rubric in [`challenges/README.md`](challenges/README.md).

## How to run

```bash
cd learning
uv sync --group embeddings
uv run --group dev jupyter lab --ip 127.0.0.1 --port 8888 --no-browser
```

To run all challenge solutions and verify parity:

```bash
for s in 08-embeddings/challenges/solutions/*.py; do
    echo "=== Running $s ==="
    PYTHONDONTWRITEBYTECODE=1 FAST_MODE=1 uv run --offline python "$s" || exit 1
done
```

## Glossary

| Term | Meaning with Concrete Evidence | Notebook |
| :--- | :--- | :---: |
| **Shifted PPMI (SPPMI)** | Shifted Positive Pointwise Mutual Information: $\max(\log \frac{P(w, c)}{P(w)P(c)} - \log k, 0)$. Adjusts raw co-occurrence counts for marginal word frequencies, suppressing stop-words and surfacing true semantic affinities. | 01, 02 |
| **Skip-gram with Negative Sampling (SGNS)** | Word2Vec architecture training target vector $u_w$ and context vector $v_c$ to maximize $\log \sigma(u_w^\top v_c)$ on positive pairs while minimizing $\sum_{j=1}^k \log \sigma(-u_w^\top v_{n_j})$ on noise samples drawn from unigram$^{0.75}$. Proven by Levy & Goldberg (2014) to implicitly factorize shifted PPMI. | 02 |
| **InfoNCE Loss** | Categorical cross-entropy contrastive loss with in-batch negatives: $-\log \frac{\exp(\text{sim}(q_i, p_i)/\tau)}{\sum_j \exp(\text{sim}(q_i, p_j)/\tau)}$. Optimizes a lower bound on mutual information between representations. | 03, 07 |
| **Matryoshka Representation Learning (MRL)** | Multi-scale representation training where early prefix slices $v_{[:d]}$ form valid lower-dimensional embeddings. Requires explicit L2-renormalization after truncation to preserve cosine similarity equivalence. | 03, 08 |
| **Reciprocal Rank Fusion (RRF)** | Rank-based score fusion formula $\text{RRF}(d) = \sum_{r} \frac{1}{k + \text{rank}_r(d)}$ with standard damping constant $k=60$. Combines disparate retrieval rankings without score calibration or scale mismatch. | 04, 08 |
| **Cross-Encoder Reranker** | Full cross-attention transformer scoring query–document pairs jointly $(q, d) \to s$. Computes rich query-document token interactions that bi-encoders cannot capture, trading compute cost for superior top-rank precision. | 04, 08 |
| **Inverted File (IVF)** | Approximate nearest neighbor index partitioning embedding space into $n_{\text{list}}$ Voronoi cells via $k$-means. At query time, only vectors inside the closest $n_{\text{probe}}$ centroids are searched. | 05, 08 |
| **Product Quantization (PQ)** | Vector compression technique dividing $\mathbb{R}^d$ into $M$ orthogonal subspaces, quantizing each to $K=256$ centroids (1 byte/subspace). Asymmetric Distance Computation (ADC) computes query-to-centroid distances without decompressing database vectors. | 05 |
| **HNSW** | Hierarchical Navigable Small World graph. Multi-layer proximity graph supporting logarithmic $O(\log N)$ nearest neighbor search with high empirical recall ($> 95$%). | 05 |
| **Procrustes Alignment** | Finding optimal orthogonal transformation matrix $R \in O(d)$ via SVD of $X^\top Y$ to minimize $\Vert X R - Y\Vert_F$, enabling zero-downtime embedding space translation. | 06 |

## Common misconceptions

- ❌ **Misconception:** Dot product and cosine similarity are always interchangeable.
  - ✅ **Reality:** Dot product equals cosine similarity **only when vectors are L2-normalized** ($\Vert u\Vert_2 = \Vert v\Vert_2 = 1$). In unnormalized spaces (e.g. raw output logits or truncated sub-vectors without renormalization), dot product scales with vector length, corrupting distance rankings (proven in Notebooks 01, 03, and 05).
- ❌ **Misconception:** Dense embedding retrieval always outperforms lexical keyword search.
  - ✅ **Reality:** Dense encoders frequently fail on out-of-vocabulary exact tokens, version numbers, configuration flags, and alphanumeric identifiers (e.g. `PORT 8085`, `TruncatedSVD`). Lexical BM25 achieves 100% precision on exact matches, making Hybrid Search (RRF) essential (proven in Notebook 04).
- ❌ **Misconception:** Two embedding models with the same dimensionality can share an index or query each other.
  - ✅ **Reality:** Different embedding models (e.g., `all-MiniLM-L6-v2` and `bge-small-en-v1.5`, both 384-d) inhabit completely different orthogonal coordinate systems. Querying a MiniLM index with BGE embeddings collapses retrieval cosine similarity to near-zero random noise (proven in Notebook 03).
- ❌ **Misconception:** Removing negative sampling from Skip-gram or InfoNCE speeds up training without harm.
  - ✅ **Reality:** Without repulsive negative gradients, contrastive networks suffer from **representation collapse**: all vectors collapse into a single ray in space where pairwise cosine similarity approaches 1.0, destroying all semantic discrimination (proven in Notebook 02).

## Data and model licenses

| Asset | Source | License | Used in |
| :--- | :--- | :--- | :--- |
| **This Repository Corpus** | Committed repo snapshot (`learnkit.data.load_repo_corpus`) | Apache-2.0 | 04, 07, Mini-Project |
| **Databricks Dolly-15k** | Hugging Face (`databricks/databricks-dolly-15k`) | CC BY-SA 3.0 | 01, 02 |
| **20 Newsgroups** | Scikit-learn (`fetch_20newsgroups`) | Public Research Dataset | 01, 05 |
| **Tiny Shakespeare** | Raw text snapshot (`learnkit.data.load_tiny_shakespeare`) | Public Domain | 01, 02 |
| **all-MiniLM-L6-v2** | Hugging Face (`sentence-transformers/all-MiniLM-L6-v2`) | Apache-2.0 | 03, 04, 05, 06, 07, Mini-Project |
| **bge-small-en-v1.5** | Hugging Face (`BAAI/bge-small-en-v1.5`) | MIT | 03, 04 |
| **ms-marco-MiniLM-L6-v2** | Hugging Face (`cross-encoder/ms-marco-MiniLM-L6-v2`) | Apache-2.0 | 04, Mini-Project |

## Official Documentation Links

| Topic | Official Documentation | Primary APIs Covered |
| :--- | :--- | :--- |
| **Sentence Transformers** | [Sentence Transformers Documentation](https://sbert.net/) | `SentenceTransformer`, `CrossEncoder`, `encode(normalize_embeddings=True)` |
| **Contrastive Losses** | [Sentence Transformers Loss Functions](https://sbert.net/docs/package_reference/sentence_transformer/losses.html) | `MultipleNegativesRankingLoss`, `MatryoshkaLoss` |
| **Faiss Vector Indexing** | [Faiss GitHub Wiki Documentation](https://github.com/facebookresearch/faiss/wiki) | `IndexFlatIP`, `IndexHNSWFlat`, `IndexIVFPQ`, `omp_set_num_threads` |
| **BM25s Fast Lexical Search** | [BM25s Official Documentation](https://bm25s.github.io/) | `bm25s.BM25`, `bm25s.tokenize`, `retrieve` |
| **Scikit-Learn TruncatedSVD** | [Scikit-Learn TruncatedSVD Documentation](https://scikit-learn.org/stable/modules/generated/sklearn.decomposition.TruncatedSVD.html) | `TruncatedSVD`, dimensionality reduction, latent semantic analysis |
| **Scikit-Learn IR Metrics** | [Scikit-Learn Ranking Metrics Documentation](https://scikit-learn.org/stable/modules/classes.html#ranking-metrics) | `ndcg_score`, `dcg_score`, linear gain ranking |
| **Datasketch MinHash** | [Datasketch Documentation](https://ekzhu.com/datasketch/minhash.html) | `MinHash`, `MinHashLSH`, Jaccard similarity estimation |
| **Google Gemini Embeddings** | [Google GenAI Embeddings Documentation](https://ai.google.dev/gemini-api/docs/embeddings) | `gemini-embedding-001`, `gemini-embedding-2`, `task_type`, MRL dimensions |
| **Google Cloud BigQuery Vector Search** | [BigQuery Vector Search Documentation](https://cloud.google.com/bigquery/docs/vector-search) | `AI.GENERATE_EMBEDDING`, `CREATE VECTOR INDEX`, `VECTOR_SEARCH`, `AI.SEARCH` |
| **Gemini Enterprise Agent Platform** | [Gemini Enterprise Retrieval Documentation](https://cloud.google.com/vertex-ai/docs/agent-builder) | Agent Retrieval, RAG Engine chunking, ranking API rerankers |
| **Apache Spark MLlib Feature Extraction** | [Apache Spark ML Features Documentation](https://spark.apache.org/docs/latest/ml-features.html) | `Word2Vec`, `BucketedRandomProjectionLSH`, `MinHashLSH` |

## Grounding

| Tier | Source | What it grounds |
| :--- | :--- | :--- |
| **Tier 1** | `Google ADK + AI Engineering` (`d62a5c59-f34a-41f2-b678-0a98c6c50a5f`) | Gemini embeddings: `gemini-embedding-001` (text, 2,048 tokens, `task_type`) vs `gemini-embedding-2` (multimodal, 8,192 tokens, task prefixes); Matryoshka default 3,072-d with recommended 768/1,536/3,072 truncation; manual L2 normalization after truncation for `-001` vs automatic for `-2`; Batch API at 50% discount; Reciprocal Rank Fusion hybrid retrieval (`k=60`) |
| **Tier 1** | `BigQuery Docs — P1` (`12841aa1-4b61-4955-9146-ed32fafadf02`) | BigQuery `AI.GENERATE_EMBEDDING` / `ML.GENERATE_EMBEDDING` TVFs, `AI.EMBED` stored scalar generation, `CREATE VECTOR INDEX` (`IVF` for small batches, ScaNN `TREE_AH` for large batches, `STORING` pre-filtering columns), `VECTOR_SEARCH` recall vs exact brute-force, `AI.SEARCH` (`HYBRID`, `VECTOR`, `AUTO`), SQL RAG architecture |
| **Tier 1** | `Gemini Enterprise Agent Platform — P1` (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825`) | Agent Retrieval (formerly Vector Search 2.0), RAG Engine chunking (default 1,024 tokens with 256 overlap), document parsers, hybrid search + RRF, semantic ranker models via ranking API, `RagRetrievalConfig` (`top_k`, `vector_distance_threshold`, `metadata_filter`) |
| **Tier 1** | `Apache Spark ML & PySpark ML` (`5d109c20-3294-4e42-9e5d-4b566ef57f6f`) | Spark `Word2Vec` (skip-gram + hierarchical softmax, `findSynonyms`), `BucketedRandomProjectionLSH`, `MinHashLSH`, OR-amplification via `numHashTables`, `approxSimilarityJoin`, `approxNearestNeighbors` |
| **Tier 1** | `Building LLMs` (`ac67d8d6-58c1-4a3c-b4f9-44d2281de43c`) | Linear classifiers on frozen embeddings for large-scale filtering (FineWeb-Edu quality classifier scoring 15T tokens from ~410k LLM annotations) |
| **Tier 2** | Primary Research Papers & Official Documentation | Mikolov et al. (2013, Word2Vec), Levy & Goldberg (2014, SGNS implicit SPPMI factorization), Reimers & Gurevych (2019, SBERT), van den Oord et al. (2018, InfoNCE), Kusupati et al. (2022, Matryoshka Representation Learning), Cormack et al. (2009, Reciprocal Rank Fusion), Jégou et al. (2011, Product Quantization ADC/SDC), Malkov & Yashunin (2016, HNSW), Robertson & Zaragoza (2009, BM25) |
| **Tier 3** | Pre-training Memory | General software engineering design patterns, instructional scaffolding, test-driven validation, and visualization aesthetics |

## Go deeper in this repository

- [`demos/adk-model-routing/`](../../demos/adk-model-routing/) — Production semantic vector routing across Gemini models achieving up to 94% token cost savings.
- [`demos/adk-context-caching/`](../../demos/adk-context-caching/) — Implicit vs explicit context caching in Google ADK with up to 90% input token discount.
- [`demos/da-unstructured-insights/`](../../demos/da-unstructured-insights/) — Unstructured analytics and revenue risk intelligence using BigQuery AI (`AI.GENERATE` + `VECTOR_SEARCH`).
- [`workshops/bigquery-ai-ml-bigframes/`](../../workshops/bigquery-ai-ml-bigframes/) — Deep-dive BigQuery ML, vector search, and BigFrames Python data engineering.
- [`workshops/agent-platform-mlops/`](../../workshops/agent-platform-mlops/) — Traditional MLOps, model registries, and multi-agent systems on Gemini Enterprise Agent Platform.
