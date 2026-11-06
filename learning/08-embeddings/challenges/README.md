# 🧩 Folder 08 challenges — Embeddings

> Every notebook ends with two 🧩 challenges. Each one asks you to implement an embedding algorithm or retrieval
> component from scratch, to prove mathematical correctness with exact numerical parity assertions, or to demonstrate
> a critical production failure mode (such as stop-word dominance, representation collapse, cross-tenant cache leakage,
> or train/test query contamination).
> The folder closes with the 🎯 **Mini-Project: "Ask This Repo" Hybrid Retrieval and Cross-Encoder Reranking Engine**,
> an end-to-end multi-modal retrieval pipeline over this repository's documentation and Python source code.

**How to work on them**

1. Try each challenge on your own first (about 30–60 minutes each). Every building block you need is in the notebook.
2. Stuck? Open **💡 Hints**. They point you at the right tool without giving the answer away.
3. Then check your work. Each notebook has a runnable reference script in [`solutions/`](solutions/), and the
   **🔎 What the reference solution finds** boxes summarize what each script measures, so you can compare numbers
   without reading its code.
4. Finish with the [🎯 Mini-Project: "Ask This Repo" Retrieval Engine](#-mini-project--ask-this-repo-hybrid-retrieval-and-reranking-engine), and grade yourself with its rubric.

## Overview and how to run the reference solutions

| Notebook | 🧩 Challenge 1 | 🧩 Challenge 2 | Reference solution | Runtime |
| :---: | :--- | :--- | :--- | :---: |
| 01 ⚡ | Shifted PPMI, TruncatedSVD & Metric Parity Proof | Raw-Count Stop-Word Dominance Break-It | [`01_solutions.py`](solutions/01_solutions.py) | ≈ 5 s |
| 02 | PyTorch SGNS & Levy-Goldberg (2014) Implicit Factorization | Representation Collapse Proof Without Negative Sampling | [`02_solutions.py`](solutions/02_solutions.py) | ≈ 10 s |
| 03 ⚡ | From-Scratch InfoNCE Parity & Matryoshka Multi-Dimension Loss | Contextual Disambiguation & Cross-Model Incompatibility | [`03_solutions.py`](solutions/03_solutions.py) | ≈ 15 s |
| 04 ⚡ | From-Scratch IR Metrics & Brute-Force Parity | Reciprocal Rank Fusion (RRF) & Cross-Encoder Reranking | [`04_solutions.py`](solutions/04_solutions.py) | ≈ 15 s |
| 05 | From-Scratch Inverted File (IVF) & Faiss HNSW | Product Quantization (PQ) ADC Parity & ADC $\ge$ SDC | [`05_solutions.py`](solutions/05_solutions.py) | ≈ 15 s |
| 06 | Semantic Router with Fallback & Tenant-Isolated Semantic Cache | MinHash LSH vs Dense & Procrustes Space Alignment | [`06_solutions.py`](solutions/06_solutions.py) | ≈ 15 s |
| 07 | Domain Contrastive Adaptation with Hard Negatives | The Train/Test Query Leakage Trap | [`07_solutions.py`](solutions/07_solutions.py) | ≈ 10 s |
| 🎯 | Mini-Project: "Ask This Repo" Retrieval Engine | | [`mini_project_reference.py`](solutions/mini_project_reference.py) | ≈ 15 s |

```bash
cd learning
# Run any individual solution:
uv run --offline python 08-embeddings/challenges/solutions/01_solutions.py
# Or verify all solutions at once:
for s in 08-embeddings/challenges/solutions/*.py; do
    echo "=== Running $s ==="
    PYTHONDONTWRITEBYTECODE=1 FAST_MODE=1 uv run --offline python "$s" || exit 1
done
```

---

## 01 · From One-Hot to Dense Vectors

[Open notebook](../01_from_one_hot_to_dense_vectors.ipynb) · [Reference solution](solutions/01_solutions.py)

### 🧩 Challenge 1 — Shifted PPMI, TruncatedSVD & Metric Parity Proof

> Construct a word co-occurrence matrix $C$ over a symmetric context window, derive shifted Positive Pointwise Mutual Information ($\text{SPPMI}_k = \max(\text{PMI} - \log k, 0)$), fit dense embeddings with `TruncatedSVD`, and prove both mathematically and empirically that nearest neighbor rankings under Euclidean distance on L2-normalized vectors are strictly identical to cosine similarity rankings ($d_E^2 = 2 - 2 \cdot \cos(u, v)$).

<details><summary>💡 Hints</summary>

- $\text{PMI}(w, c) = \log \frac{C(w, c) \cdot N}{\sum_j C(w, j) \cdot \sum_i C(i, c)}$.
- After fitting `TruncatedSVD`, normalize embeddings: $v_{\text{norm}} = v / \Vert v\Vert_2$.
- For unit vectors, $\Vert u - v\Vert_2^2 = \Vert u\Vert^2 + \Vert v\Vert^2 - 2 u^\top v = 2 - 2 \cos(u, v)$.
- Use `learnkit.assert_close(euc_dist**2, 2.0 - 2.0 * cos_sim, atol=1e-10)`.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Euclidean distance squared strictly matches $2 - 2 \cdot \cos(u, v)$ across all tested words with maximum residual error $< 10^{-15}$.
- Nearest neighbor rankings produced by sorting Euclidean distance ascending vs cosine similarity descending match 100% element-for-element.

</details>

### 🧩 Challenge 2 — Raw-Count Stop-Word Dominance Break-It

> Demonstrate why raw co-occurrence counts fail in semantic retrieval: high-frequency stop words (like `"the"`, `"and"`, `"of"`, `"in"`) co-occur with nearly all terms, dominating the top raw nearest neighbors. Show how shifted PPMI's marginal frequency discounting ($\log P(w, c) - \log P(w) - \log P(c)$) eliminates stop-word dominance, suppressing stop words to $\le 5$% while surfacing true topical domain terms.

<details><summary>💡 Hints</summary>

- Compare top-10 neighbors under raw co-occurrence count $C[q, :]$ vs shifted PPMI $\text{SPPMI}_k[q, :]$.
- Compute the proportion of stop words in both top-10 lists.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- In raw counts for `"fiscal"`, uninformative stop words account for 30% to 40% of top neighbors (`"the"`, `"and"`, `"a"`).
- In shifted PPMI, stop-word presence drops to 0.0%, surfacing relevant economic domain terms (`"economy"`, `"government"`, `"growth"`, `"treasury"`, `"legislation"`).

</details>

---

## 02 · Word2Vec from Scratch

[Open notebook](../02_word2vec_from_scratch.ipynb) · [Reference solution](solutions/02_solutions.py)

### 🧩 Challenge 1 — PyTorch SGNS & Levy-Goldberg (2014) Implicit Factorization

> Build Skip-gram with Negative Sampling (SGNS) using PyTorch `nn.Embedding` for target and context weights, a unigram$^{0.75}$ negative sampler, and frequent-word subsampling ($P_{\text{keep}} \approx \sqrt{t/f(w)}$). Train on co-occurrence pairs and empirically verify Levy & Goldberg's landmark theorem (NeurIPS 2014): the learned dot products $u_w^\top v_c$ strongly correlate ($r > 0.40$) with the shifted PPMI matrix $\text{SPPMI}_k(w, c)$.

<details><summary>💡 Hints</summary>

- The SGNS loss is $-\log \sigma(u_w^\top v_c) - \sum_{j=1}^k \log \sigma(-u_w^\top v_{n_j})$.
- After training, compute dot products $u_w^\top v_c$ on observed co-occurrence pairs and evaluate Pearson correlation against $\text{SPPMI}_k(w, c)$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Across over 2,000 unique co-occurrence pairs, learned SGNS dot products achieve a Pearson correlation of $r = 0.582$ with $\text{SPPMI}_5$, confirming Levy & Goldberg's theoretical equivalence.

</details>

### 🧩 Challenge 2 — Representation Collapse Proof Without Negative Sampling

> What happens if negative sampling is omitted ($k=0$)? Demonstrate that minimizing positive pair distance alone causes catastrophic **representation collapse**: without repulsive forces pushing unobserved pairs apart, all word vectors collapse into a single ray in embedding space, driving mean pairwise cosine similarity to $> 0.85$, whereas a model trained with negative sampling preserves a diverse, healthy semantic geometry (mean cosine $\approx 0.0$).

<details><summary>💡 Hints</summary>

- Train a model with loss $-\log \sigma(u_w^\top u_c)$ and no negative samples.
- Compute the full pairwise cosine similarity matrix and evaluate `np.nanmean(sims)` excluding the diagonal.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Without negative sampling, vectors collapse: mean pairwise cosine similarity reaches $0.887$ ($\text{std} = 0.077$).
- With negative sampling ($k=5$), representations remain well-separated: mean pairwise cosine similarity is $-0.026$ ($\text{std} = 0.315$).

</details>

---

## 03 · Contextual and Sentence Embeddings

[Open notebook](../03_contextual_and_sentence_embeddings.ipynb) · [Reference solution](solutions/03_solutions.py)

### 🧩 Challenge 1 — From-Scratch InfoNCE Parity & Matryoshka Multi-Dimension Loss

> 1. Implement InfoNCE contrastive loss from scratch: $\mathcal{L} = -\frac{1}{B} \sum_{i} \left( \frac{q_i \cdot p_i}{\tau} - \log \sum_{j} \exp\left(\frac{q_i \cdot p_j}{\tau}\right) \right)$. Verify numerical parity and analytical gradient parity against PyTorch `F.cross_entropy(sim / tau, arange(B))` within $\text{atol} < 10^{-6}$.
> 2. Implement Matryoshka Representation Learning (MRL) loss across prefix dimensions $[16, 32, 48, 64]$.
> 3. Prove why L2-renormalization is mathematically mandatory after truncation: show that unnormalized truncated dot products deviate significantly from true cosine similarity because sub-vector norms shrink ($< 0.85$), while renormalized dot products match cosine similarity to machine precision ($< 10^{-10}$).

<details><summary>💡 Hints</summary>

- Use `torch.logsumexp(sim_matrix, dim=-1)` and subtract `torch.diag(sim_matrix)`.
- For MRL truncation: sub-vector norm $\Vert v_{[:d]}\Vert_2$ is strictly less than 1.0. Renormalize with $\tilde{v} = v_{[:d]} / \Vert v_{[:d]}\Vert_2$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- From-scratch InfoNCE loss matches `F.cross_entropy` with maximum absolute difference $< 9.54 \times 10^{-7}$; gradient error $< 1.49 \times 10^{-8}$.
- Sub-vector norms shrink to $0.273$ at dim 16 and $0.501$ at dim 32. Renormalization restores exact cosine similarity parity ($10^{-10}$).

</details>

### 🧩 Challenge 2 — Contextual Disambiguation & Cross-Model Incompatibility

> 1. Contextual Disambiguation: Extract token embeddings from `all-MiniLM-L6-v2` for the word `"bank"` in two sentences: *"The fisherman sat on the muddy river bank"* vs *"The investment bank approved the commercial loan"*. Prove that contextual representations diverge ($\cos < 0.75$), whereas static embeddings yield $\cos = 1.0$.
> 2. Cross-Model Incompatibility: Encode queries and documents with both `all-MiniLM-L6-v2` and `BAAI/bge-small-en-v1.5` (both 384-d). Prove that cross-model retrieval collapses to near-zero random cosine similarity ($< 0.35$ vs $> 0.70$ within-model).

<details><summary>💡 Hints</summary>

- Use `encoder.encode(sentences, output_value="token_embeddings")` and index the token position of `"bank"`.
- Compute dot product between normalized MiniLM query embedding and normalized BGE document embedding.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Contextual cosine similarity between the two meanings of `"bank"` is $0.724$, reflecting distinct contextual semantics.
- Within-model query-document cosine is $0.720$ (MiniLM) and $0.785$ (BGE). Cross-model cosine collapses to $0.222$ and $0.241$, confirming vector space incompatibility.

</details>

---

## 04 · Semantic Search from Scratch

[Open notebook](../04_semantic_search_from_scratch.ipynb) · [Reference solution](solutions/04_solutions.py)

### 🧩 Challenge 1 — From-Scratch Retrieval Metrics & Brute-Force Parity

> 1. Implement Recall@K, MRR@K, and nDCG@K from scratch. Verify exact parity of nDCG@K with `sklearn.metrics.ndcg_score` to machine precision ($\text{atol} < 10^{-10}$).
> 2. Prove brute-force top-$k$ cosine search parity with `sklearn.neighbors.NearestNeighbors(metric="cosine", algorithm="brute")`.

<details><summary>💡 Hints</summary>

- Scikit-learn's `ndcg_score` uses linear gain: $\sum \frac{\text{rel}_i}{\log_2(i + 2)}$.
- NearestNeighbors cosine distance equals $1.0 - \cos(u, v)$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- From-scratch nDCG@K matches `sklearn.metrics.ndcg_score` across $k \in [2, 3, 5, 6]$ with maximum difference $< 2.22 \times 10^{-16}$.
- Brute-force cosine top-5 candidate indices match `NearestNeighbors` 100% identically.

</details>

### 🧩 Challenge 2 — Reciprocal Rank Fusion (RRF) & Cross-Encoder Reranking

> Ingest this repository's documentation (`load_repo_corpus("docs")`), build a sparse BM25 index (`bm25s`) and a dense semantic index (`all-MiniLM-L6-v2`), fuse their rankings with Reciprocal Rank Fusion ($k=60$), and rerank top candidates with `CrossEncoder("cross-encoder/ms-marco-MiniLM-L6-v2")`.
> Evaluate across exact identifier queries (where BM25 dominates) and semantic paraphrase queries (where dense dominates), proving that hybrid retrieval achieves higher recall than either single modality.

<details><summary>💡 Hints</summary>

- RRF score: $\text{score}(d) = \frac{1}{60 + \text{rank}_{\text{dense}}(d)} + \frac{1}{60 + \text{rank}_{\text{bm25}}(d)}$.
- Pass pairs `[(query, chunk_text), ...]` to `reranker.predict()`.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- BM25-only achieves Recall@5 of $0.379$; Dense-only achieves $0.102$.
- Hybrid RRF + Cross-Encoder reranking achieves Recall@5 of $0.424$, strictly surpassing both single-modality retrievers.

</details>

---

## 05 · Vector Indexes and Approximate Nearest Neighbors (ANN)

[Open notebook](../05_vector_indexes_and_ann.ipynb) · [Reference solution](solutions/05_solutions.py)

### 🧩 Challenge 1 — From-Scratch Inverted File (IVF) & Faiss HNSW

> Build an Inverted File (IVF) coarse-quantization index from scratch using $k$-means Voronoi cells.
> 1. Verify that when sweeping $n_{\text{probe}}$ to maximum ($n_{\text{probe}} = n_{\text{list}}$), IVF achieves Recall@10 $\ge 0.95$ (1.0 vs brute force).
> 2. Benchmark `faiss.IndexHNSWFlat` and verify Recall@10 $\ge 0.90$ under capped CPU thread constraints (`faiss.omp_set_num_threads(2)`).

<details><summary>💡 Hints</summary>

- Inverted lists map each centroid $c \in \lbrace 0, \dots, n_{\text{list}}-1\rbrace$ to its assigned vector indices.
- At query time, compute distances from query to centroids, select closest $n_{\text{probe}}$ clusters, and search all candidates within them.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- From-scratch IVF achieves Recall@10 of $1.0000$ at max $n_{\text{probe}}=16$.
- Faiss `IndexHNSWFlat` achieves Recall@10 of $0.9975$ with sub-millisecond retrieval.

</details>

### 🧩 Challenge 2 — Product Quantization (PQ): ADC Parity & ADC $\ge$ SDC

> Implement Product Quantization with $M$ orthogonal subspaces and $K=8$ centroids per subspace.
> 1. Prove that Asymmetric Distance Computation (ADC) distance $d_{\text{ADC}}(q, x) = \sum_{m} \Vert q^m - C_m[c_m]\Vert^2$ strictly equals the exact Euclidean distance from unquantized query $q$ to the reconstructed vector $\hat{x}$ within $10^{-5}$.
> 2. Prove that ADC Recall@K $\ge$ Symmetric Distance Computation (SDC) Recall@K at identical code size, because ADC avoids query quantization noise.

<details><summary>💡 Hints</summary>

- Reconstructed vector: $\hat{x} = [C_0[c_0], \dots, C_{M-1}[c_{M-1}]]$.
- SDC quantizes both query and database vectors: $d_{\text{SDC}}(q, x) = \sum_m \Vert C_m[q_m^{\text{code}}] - C_m[x_m^{\text{code}}]\Vert^2$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- ADC distances match exact Euclidean distances to reconstructed vectors with maximum difference $< 4.44 \times 10^{-16}$.
- On repository document embeddings, ADC achieves Recall@5 of $0.9750$ vs SDC Recall@5 of $0.8500$ (+12.5% recall advantage for ADC).

</details>

---

## 06 · Embeddings for AI Engineers

[Open notebook](../06_embeddings_for_ai_engineers.ipynb) · [Reference solution](solutions/06_solutions.py)

### 🧩 Challenge 1 — Semantic Router with Fallback & Tenant-Isolated Semantic Cache

> 1. Implement a Semantic Router that routes user prompts to specialized subagents (`code_expert`, `billing_expert`) based on cosine similarity to prototype centroids, falling back to `fallback_general_llm` when maximum similarity is below a confidence threshold ($0.35$).
> 2. Implement a Tenant-Isolated Semantic Cache. Demonstrate that while an unscoped cache causes catastrophic cross-tenant privacy leaks, tenant-scoped cache keys strictly prevent unauthorized cache hits.

<details><summary>💡 Hints</summary>

- Encode prototype utterances and compute route centroids.
- Store cache entries as `(tenant_id, query_embedding, response)`. Search only within entries matching the querying tenant.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Semantic router dispatches Python code to `code_expert` (confidence $0.472$), invoice queries to `billing_expert` ($0.506$), and quantum electrodynamics to `fallback_general_llm` ($0.080$).
- Tenant-isolated cache grants Acme a cache HIT (sim $0.805$) on a semantic paraphrase, while Initech querying the exact same prompt gets a cache MISS ($0.000$), eliminating cross-tenant leakage.

</details>

### 🧩 Challenge 2 — MinHash LSH vs Dense Embeddings & Procrustes Space Alignment

> 1. Compare MinHash LSH (`datasketch`) with dense embeddings (`all-MiniLM-L6-v2`) on near-duplicates vs semantic paraphrases. Show that MinHash detects syntactic duplicates while failing on paraphrases, whereas dense embeddings capture semantic meaning.
> 2. Implement orthogonal Procrustes alignment (`scipy.linalg.orthogonal_procrustes`) to map legacy embeddings into a new vector space, proving $R^\top R = I$ and query alignment fidelity $> 0.95$.

<details><summary>💡 Hints</summary>

- Compute MinHash Jaccard on token shingles vs cosine similarity on normalized dense vectors.
- $R,$ `_` $=$ `orthogonal_procrustes`$(X_{\text{old}}, Y_{\text{new}})$. Transform old queries with $Q_{\text{aligned}} = Q_{\text{old}} R$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Near-duplicate: MinHash Jaccard $= 0.828$, Dense Cosine $= 0.948$.
- Paraphrase: MinHash Jaccard $= 0.039$ (fails), Dense Cosine $= 0.589$ (succeeds).
- Procrustes matrix $R$ is strictly orthogonal ($\Vert R^\top R - I\Vert < 1.33 \times 10^{-15}$) and aligns held-out queries with $0.9998$ cosine fidelity.

</details>

---

## 07 · Fine-Tune an Embedding Model

[Open notebook](../07_fine_tune_an_embedding_model.ipynb) · [Reference solution](solutions/07_solutions.py)

### 🧩 Challenge 1 — Domain Contrastive Adaptation with Hard Negatives

> Fine-tune a domain projection adapter on repository documentation chunks using in-batch InfoNCE contrastive loss ($\tau = 0.05$). Verify that domain adaptation improves held-out Recall@5 and MRR@10 over the base pretrained embedding model.

<details><summary>💡 Hints</summary>

- Initialize adapter $f(x) = \text{normalize}(W x)$ with $W = I$.
- Evaluate retrieval metrics before and after fine-tuning on held-out query-target pairs.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- On held-out domain queries, pre-trained base model achieves Recall@5 of $0.2500$ and MRR@10 of $0.1812$.
- After domain contrastive adaptation, Recall@5 doubles to $0.5000$ and MRR@10 increases to $0.3542$ (+95% relative improvement).

</details>

### 🧩 Challenge 2 — The Train/Test Query Leakage Trap

> Demonstrate the catastrophic evaluation bug where test queries contaminate the training set. Show that train/test leakage inflates MRR and recall to artificial perfection ($1.0000$), masking true out-of-distribution performance and producing a metric inflation $> +0.25$ MRR.

<details><summary>💡 Hints</summary>

- Train an adapter on evaluation query-chunk pairs, then evaluate on both the contaminated queries and genuinely unseen domain queries.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Contaminated evaluation reports MRR@10 $= 1.0000$ and Recall@5 $= 1.0000$.
- Genuinely unseen domain queries achieve MRR@10 $= 0.2778$ and Recall@5 $= 0.2500$.
- Train/test leakage creates $+0.7222$ artificial MRR inflation, exposing the danger of benchmark contamination.

</details>

---

## 🎯 Mini-Project — "Ask This Repo" Hybrid Retrieval and Reranking Engine

[Reference solution](solutions/mini_project_reference.py)

### The task

Build an end-to-end, multi-modal hybrid retrieval engine that searches this repository's Markdown documentation (21 READMEs) and Python source code (32 files) with sub-second latency and high top-rank precision.

Your pipeline must execute in under 30 seconds on CPU, implementing:
1. **Structure-Aware Ingestion:**
   - Markdown documents chunked by section headers (`#`, `##`, `###`).
   - Python files parsed via Python `ast` into functions, classes, and module docstrings.
2. **Dual-Index Hybrid Architecture:**
   - Sparse lexical index using `bm25s` (BM25Okapi).
   - Dense semantic index using `faiss.IndexFlatIP` over L2-normalized `all-MiniLM-L6-v2` embeddings.
   - Score fusion via Reciprocal Rank Fusion (**RRF, $k=60$**).
   - Two-stage reranking via `CrossEncoder("cross-encoder/ms-marco-MiniLM-L6-v2")`.
3. **Comprehensive IR Evaluation:**
   - Benchmark Recall@5, MRR@10, and nDCG@10 across Dense-only, BM25-only, Hybrid RRF, and Hybrid + Cross-Encoder.
   - Compute bootstrap 95% confidence intervals (`learnkit.stats.bootstrap_ci`).
   - Measure query latency percentiles (p50 and p95 ms via `learnkit.meters.measure_latency`).
4. **Diagnostic Visualizations:**
   - Save a 3-panel figure to `.cache/artifacts/08/mini_project_ask_this_repo.png` showing:
     - Panel 1: IR metrics with 95% bootstrap error bars.
     - Panel 2: Log-scale p50 and p95 query latency profile.
     - Panel 3: Query regime performance breakdown (Exact ID vs Semantic Paraphrase).

### Acceptance criteria

- [x] Must run completely offline with no network requests (`local_files_only=True`).
- [x] Must execute end-to-end in $< 30$ seconds on CPU.
- [x] Ingestion must parse both docs and code with structure-aware chunking ($\ge 250$ chunks).
- [x] Dual-index engine must combine `bm25s` and `faiss` dense embeddings with RRF ($k=60$).
- [x] Cross-Encoder reranker must evaluate over top RRF candidates.
- [x] Must report Recall@5, MRR@10, and nDCG@10 with bootstrap 95% confidence intervals.
- [x] Must report p50 and p95 latency via `learnkit.meters.measure_latency`.
- [x] Diagnostic 3-panel plot must be saved to `learnkit.artifact_path("08", "mini_project_ask_this_repo.png")`.

### Grading rubric

| Grade | Criteria |
| :--- | :--- |
| **Exemplary (100%)** | Full pipeline runs in $< 30$s; structure-aware Markdown and AST code chunking; dual-index BM25 + Faiss MiniLM with RRF ($k=60$); CrossEncoder reranker; complete evaluation table with bootstrap 95% CIs and p50/p95 latency; 3-panel publication-grade figure saved to artifacts; exact identifier vs paraphrase regime trade-off demonstrated. |
| **Proficient (80%)** | Pipeline executes and ingests docs and code; hybrid search and cross-encoder implemented; evaluation table reported with metrics; 3-panel figure generated; but lacks AST code parsing (e.g. naive line splitting) or omits bootstrap confidence intervals. |
| **Developing (50%)** | Engine implements dense or BM25 search only without RRF fusion or reranking; evaluation incomplete; figure missing. |
| **Incomplete (0%)** | Script crashes, attempts network downloads, or fails to implement the required dual-index retrieval pipeline. |
