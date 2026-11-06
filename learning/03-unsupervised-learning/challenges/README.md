# 🧩 Folder 03 challenges — Unsupervised Learning

> Every notebook ends with two 🧩 challenges. Each one asks you to extend a model you built from scratch,
> or to prove its properties with a mathematical parity check or benchmark against scikit-learn.
> The folder closes with a 🎯 mini-project that strings everything together: discovering user intents from raw,
> unlabelled prompts using embedding-based clustering and LLM taxonomy naming.

**How to work on them**

1. Try each challenge on your own first (about 30–60 minutes each). Every building block you need is in the notebook.
2. Stuck? Open **💡 Hints**. They point you at the right mathematical formulation and algorithmic step without giving the answer away.
3. Then check your work. Each notebook has a runnable reference script in [`solutions/`](solutions/), and the
   **🔎 What the reference solution finds** boxes summarize what each script measures, so you can compare numbers
   without reading its code.
4. Finish with the [🎯 mini-project](#-mini-project--unsupervised-intent-discovery-from-raw-prompts), and grade yourself with its rubric.

## Overview and how to run the reference solutions

| Notebook | 🧩 Challenge 1 | 🧩 Challenge 2 | Reference solution | Runtime |
| :---: | :--- | :--- | :--- | :---: |
| 01 ⚡ | Weighted k-means from scratch | Mini-batch k-means (Sculley 2010) | [`01_solutions.py`](solutions/01_solutions.py) | ≈ 8 s |
| 02 | DBSCAN from scratch | GMM EM from scratch & BIC selection | [`02_solutions.py`](solutions/02_solutions.py) | ≈ 10 s |
| 03 ⚡ | SVD PCA from scratch & sign flip | Trustworthiness from scratch & manifold comparison | [`03_solutions.py`](solutions/03_solutions.py) | ≈ 25 s |
| 04 | Isolation Forest path length from scratch | Anomaly ensemble (IF + LOF + PCA) | [`04_solutions.py`](solutions/04_solutions.py) | ≈ 10 s |
| 05 | NMF multiplicative updates from scratch | Topic coherence (NPMI) from scratch | [`05_solutions.py`](solutions/05_solutions.py) | ≈ 12 s |
| 06 ⚡ | Semantic cache threshold optimizer | Near-duplicate deduplication & OOD guardrail | [`06_solutions.py`](solutions/06_solutions.py) | ≈ 20 s |
| 07 ☁️ | Cosine k-means on embeddings in SQL | PCA anomaly detection with autoencoders | hints only (needs GCP sandbox) | — |
| 🎯 | Mini-project: Unsupervised Intent Discovery | | [`mini_project_reference.py`](solutions/mini_project_reference.py) | ≈ 25 s |

```bash
cd learning
uv run --offline python 03-unsupervised-learning/challenges/solutions/01_solutions.py
# … one script per notebook; 06 and mini-project use the committed synthetic LLM fixture
uv run --offline python 03-unsupervised-learning/challenges/solutions/mini_project_reference.py
```

Every script is **standalone**: it re-implements the few notebook functions it needs, so you can read it top to bottom.
It prints what it finds, **asserts** it (the script fails loudly if a number drifts), and ends with
`✅ Notebook NN challenge solutions passed`. One helper is shared: `06_solutions.py` and the mini-project import
[`ai_engineering_data.py`](solutions/ai_engineering_data.py), a copy of notebook 06's masking and dataset helpers. Both read LLM
answers from the committed synthetic fixture `learning/shared/fixtures/llm/03_intent_naming.jsonl` through
`learnkit.llm`, so they need no network and cost nothing. Only the mini-project saves a figure, under
`learning/.cache/artifacts/03/` (git-ignored).

---

## 01 · k-Means from scratch

[Open the notebook](../01_kmeans_from_scratch.ipynb) · [reference solution](solutions/01_solutions.py)

### 🧩 Challenge 1 — Weighted k-means from scratch

> Add sample weights $w_i \ge 0$ to `update`, `inertia`, `lloyd` and `kmeans_pp` (the first centroid is drawn with
> probability $p_i = w_i / \sum w$, and candidate distances are weighted by $w \cdot D^2$). Prove that starting from
> `kmeans_plusplus(X, k, sample_weight=w)` your weighted Lloyd matches `KMeans(..., sample_weight=w)` exactly (ARI 1.0,
> inertia match within 1e-6), and prove that integer sample weights produce results identical to duplicating dataset rows.

<details><summary>💡 Hints</summary>

- Centroid update: $\mu_c = \frac{\sum_{i \in c} w_i x_i}{\sum_{i \in c} w_i}$. Use `np.bincount(labels, weights=w)` for the denominator and `np.add.at` on weighted points $X \cdot w[:, \text{None}]$ for the numerator.
- Inertia: weighted sum of squared Euclidean distances $J = \sum_{i} w_i \Vert x_i - \mu_{\text{label}(i)}\Vert^2$.
- Row duplication test: construct integer weights $w \in \lbrace 1, 2, 3\rbrace$, duplicate rows via `np.repeat(X, w, axis=0)`, and assert that running standard Lloyd on duplicated rows yields the exact same centroids and inertia as running weighted Lloyd on the original rows.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Exact parity against scikit-learn: ARI = 1.0000, scratch inertia = 3,378.13 vs ref KMeans = 3,378.13 (max difference $< 10^{-12}$).
- Integer weights equivalence: weighted centroids match row-duplicated centroids to float precision (max $|\Delta| = 1.11 \times 10^{-16}$).
- Weighting is computationally superior to duplication: identical mathematical minima without expanding memory footprints.

</details>

### 🧩 Challenge 2 — Mini-batch k-means from scratch (Sculley 2010)

> Implement Sculley's (2010) online streaming algorithm: sample mini-batches of size $b$, assign batch points to nearest centroids,
> and update each centroid with learning rate $\eta = 1 / v_c$ where $v_c$ is the running count of points assigned to centroid $c$.
> Compare final inertia on 100,000 points against full Lloyd and scikit-learn's `MiniBatchKMeans`.

<details><summary>💡 Hints</summary>

- Per-centroid learning rate: track integer count $v_c$ per center. When a batch point $x$ is assigned to $c$, increment $v_c \leftarrow v_c + 1$ and take step $c \leftarrow (1 - \eta) c + \eta x$ where $\eta = 1 / v_c$.
- Seed with k-means++ on a small initial slice to avoid empty clusters.
- Compare wall-clock efficiency and overall inertia on a 100,000-point synthetic blob dataset.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Visiting only 30.7% of the dataset (30,720 points across 60 batches of size 512), Sculley's algorithm converges to an inertia of 199,894, matching full Lloyd (199,962) and scikit-learn's `MiniBatchKMeans` (199,903) within 0.03%.
- Speedup exceeds $5\times$ over full batch iterations while preserving cluster structure.

</details>

---

## 02 · Density, hierarchical, and probabilistic clustering

[Open the notebook](../02_density_hierarchical_and_probabilistic_clustering.ipynb) · [reference solution](solutions/02_solutions.py)

### 🧩 Challenge 1 — DBSCAN from scratch

> Implement DBSCAN from scratch using $\epsilon$-neighborhood queries and breadth-first search (BFS) cluster expansion.
> Prove exact core-sample identification (`core_sample_indices_` equality) and ARI $\ge 0.99$ against `sklearn.cluster.DBSCAN` on noisy moons.

<details><summary>💡 Hints</summary>

- Core points: points with $\ge$ `min_samples` neighbors within Euclidean radius $\epsilon$ (including the point itself).
- Cluster expansion: iterate over unvisited core points, assign a new cluster ID, and explore all reachable core points using a FIFO queue. Non-core points reached during expansion become border points.
- Points never reached by any core expansion remain noise (label $-1$).

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Core samples match scikit-learn byte-for-byte (`np.array_equal` is `True`, 295 core points identified).
- Clustering agreement on two moons reaches ARI = 1.0000.
- Density expansion correctly tracks arbitrary non-convex manifolds where distance-to-mean clustering (k-means) fails.

</details>

### 🧩 Challenge 2 — Gaussian Mixture EM from scratch & BIC selection

> Implement Gaussian Mixture Expectation-Maximization (EM) from scratch with full covariance matrices.
> Prove log-likelihood convergence to within $10^{-3}$ against `GaussianMixture` when started from the same initialization,
> and implement Bayesian Information Criterion (BIC) to identify the true number of mixture components $K$.

<details><summary>💡 Hints</summary>

- E-step: calculate posterior responsibilities $\gamma_{ik} = \frac{\pi_k \mathcal{N}(x_i | \mu_k, \Sigma_k)}{\sum_j \pi_j \mathcal{N}(x_i | \mu_j, \Sigma_j)}$. Compute log-densities via Cholesky decomposition $\Sigma = L L^T$ for numerical stability.
- M-step: update mixture weights $\pi_k = N_k / N$, means $\mu_k = \frac{1}{N_k} \sum_i \gamma_{ik} x_i$, and covariances $\Sigma_k = \frac{1}{N_k} \sum_i \gamma_{ik} (x_i - \mu_k)(x_i - \mu_k)^T + \epsilon I$.
- BIC formula: $\text{BIC} = -2 \ln \hat{L} + p \ln N$, where parameter count $p = (K - 1) + K d + K \frac{d(d+1)}{2}$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Mean log-likelihood matches scikit-learn's `GaussianMixture.score` within machine precision ($\Delta = 8.88 \times 10^{-16}$).
- BIC profile sweeps $K \in \lbrace 1, \dots, 6\rbrace$: $[5011.7, 3717.6, \mathbf{3313.5}, 3347.6, 3377.4, 3411.5]$. Minimum sharply identifies true $K=3$.

</details>

---

## 03 · Dimensionality reduction: PCA, t-SNE, and UMAP

[Open the notebook](../03_dimensionality_reduction_pca_tsne_umap.ipynb) · [reference solution](solutions/03_solutions.py)

### 🧩 Challenge 1 — SVD PCA from scratch & sign alignment

> Build PCA via Singular Value Decomposition ($X_c = U S V^T$) from scratch. Enforce scikit-learn's `svd_flip` deterministic sign
> convention, prove projected training and test scores match `sklearn.decomposition.PCA` within $10^{-6}$ max absolute error, and verify reconstruction MSE.

<details><summary>💡 Hints</summary>

- Center data: $X_c = X - \bar{X}$.
- Economic SVD: `np.linalg.svd(Xc, full_matrices=False)`. Explained variance per component is $S_k^2 / (n - 1)$.
- `svd_flip`: for each right singular vector (row of $V^T$), locate the element with the maximum absolute magnitude. If negative, multiply that row by $-1$.
- Transform: $Z = (X - \bar{X}) V_{\text{flipped}}^T$. Inverse transform: $\hat{X} = Z V_{\text{flipped}} + \bar{X}$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Explained variance ratio matches scikit-learn to within $3.6 \times 10^{-16}$.
- Projection error on train and out-of-sample test splits of handwritten digits: max $|\Delta| = 2.2 \times 10^{-13}$.
- Reconstruction MSE with 10 components drops from 74.3 to 4.92, capturing over 58% of image variance.

</details>

### 🧩 Challenge 2 — Trustworthiness from scratch & manifold comparison

> Implement neighborhood trustworthiness $T(k)$ from scratch. Verify mathematical equality to $10^{-10}$ against `sklearn.manifold.trustworthiness`,
> and compare local structure preservation across linear PCA, t-SNE, and UMAP embeddings.

<details><summary>💡 Hints</summary>

- $T(k) = 1 - \frac{2}{n k (2n - 3k - 1)} \sum_{i=1}^n \sum_{j \in U_i^{(k)}} (r(i, j) - k)$, where $U_i^{(k)}$ are points in the map's $k$-neighborhood that are NOT in the original $k$-neighborhood, and $r(i, j)$ is the rank of point $j$ in the original space.
- Ranks are 1-based and exclude self.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Trustworthiness matches scikit-learn to machine precision ($\Delta = 0.00 \times 10^0$).
- At $k=5$ on digits: PCA achieves $T = 0.872$, whereas non-linear manifolds preserve local topologies drastically better: UMAP reaches $T = 0.987$ and t-SNE reaches $T = 0.993$.

</details>

---

## 04 · Anomaly and novelty detection

[Open the notebook](../04_anomaly_and_novelty_detection.ipynb) · [reference solution](solutions/04_solutions.py)

### 🧩 Challenge 1 — Isolation Forest path length from scratch

> Implement binary isolation tree recursion, compute average path length normalization $c(n) = 2(\ln(n-1) + \gamma) - 2(n-1)/n$,
> and calculate anomaly score $s(x, n) = 2^{-\mathbb{E}(h(x))/c(n)}$. Verify that isolated anomalies receive significantly higher scores than inliers and achieve PR-AUC $> 0.90$.

<details><summary>💡 Hints</summary>

- Recursively split features: at each node, pick a random feature $j$ and a random uniform split threshold between $\min(X_j)$ and $\max(X_j)$.
- Base cases: node depth reaches $\lceil \log_2(n) \rceil$, sample size $n \le 1$, or all feature values identical.
- Leaf adjustment: evaluation path length is depth plus $c($`node_size`$)$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Scratch Isolation Forest scores inliers at mean $0.405$ and isolated anomalies at $0.693$.
- Precision-Recall AUC reaches $0.9976$ (matching scikit-learn's $1.0000$).

</details>

### 🧩 Challenge 2 — Anomaly detection ensemble (IF + LOF + PCA)

> Combine tree-based partitioning (Isolation Forest), local density estimation (LOF with `novelty=True`), and geometric subspace projection (PCA reconstruction error) into a calibrated anomaly detection ensemble. Evaluate PR-AUC and calibrate detection thresholds using expected contamination.

<details><summary>💡 Hints</summary>

- Normalize each detector's score distribution to zero mean and unit variance ($z$-score) before averaging.
- Calibrate binary decision boundary by picking the score threshold corresponding to the expected contamination quantile (e.g. 91st percentile for 9% contamination).

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Individual PR-AUC: Isolation Forest $0.999$, LOF $1.000$, PCA reconstruction $0.997$.
- Ensemble score achieves perfect $1.000$ PR-AUC, combining orthogonal geometric, density, and isolation inductive biases.
- Contamination-calibrated cutoff flags 49 candidates with $100$% precision and $98.0$% recall.

</details>

---

## 05 · Topic discovery on text

[Open the notebook](../05_topic_discovery_on_text.ipynb) · [reference solution](solutions/05_solutions.py)

### 🧩 Challenge 1 — NMF multiplicative updates from scratch

> Implement Lee & Seung's (2001) multiplicative updates for Frobenius non-negative matrix factorization:
> $W \leftarrow W \circ \frac{X H^T}{W H H^T}$ and $H \leftarrow H \circ \frac{W^T X}{W^T W H}$. Prove exact convergence to scikit-learn's `NMF(solver='mu', init='custom')` and verify monotonic loss descent.

<details><summary>💡 Hints</summary>

- Start both implementations from identical random non-negative $W_0, H_0$.
- Add a tiny $\epsilon = 10^{-12}$ to denominators to prevent division by zero.
- Compute Frobenius loss $L = \frac{1}{2} \Vert X - WH\Vert_F^2$ at each step and assert $\Delta L \le 10^{-10}$.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Absolute parity against scikit-learn: $\max |\Delta W| = 0.0$, $\max |\Delta H| = 0.0$.
- Monotonic decrease: initial loss $1,106.05$ descends continuously to $670.08$ with zero upward steps.

</details>

### 🧩 Challenge 2 — Topic coherence (NPMI) from scratch

> Implement Normalized Pointwise Mutual Information (NPMI) from scratch using document co-occurrence counts.
> Compute coherence across the top-10 words of topics discovered by NMF-Frobenius, NMF-KL, and LDA on 20 Newsgroups.

<details><summary>💡 Hints</summary>

- Co-occurrence matrix: $C = B^T B$, where $B$ is the binary document-term occurrence matrix.
- Word pair score: $\text{NPMI}(w_1, w_2) = \frac{\ln(P(w_1, w_2) / (P(w_1) P(w_2)))}{-\ln P(w_1, w_2)}$, bounded in $[-1, +1]$.
- Average across all distinct pairs $\binom{10}{2} = 45$ among each topic's top-10 terms.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Coherence scores: NMF-Frobenius ($+0.181$), NMF-KL ($+0.149$), LDA ($+0.294$).
- Coherence correlates directly with human interpretability: LDA forms dense semantic clusters around specific vocabularies (e.g. space missions, baseball stats).

</details>

---

## 06 · Unsupervised learning for AI engineers

[Open the notebook](../06_unsupervised_learning_for_ai_engineers.ipynb) · [reference solution](solutions/06_solutions.py)

### 🧩 Challenge 1 — Semantic cache threshold optimizer

> Evaluate a production semantic cache on FAQ questions, valid paraphrases, and adversarial near-misses.
> Construct an operating curve sweeping similarity threshold $\tau$, calibrate $\tau^*$ to maximize separation between valid hits and false activations, and compute cache efficiency.

<details><summary>💡 Hints</summary>

- Embed canonical FAQ questions and query pools with unit-normalized MiniLM embeddings.
- Sweep $\tau \in [0.50, 0.85]$. Compute paraphrase hit rate vs near-miss false-hit rate.
- Pick $\tau^*$ maximizing the discriminative margin.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Operating curve: at low $\tau=0.50$, near-miss false hit rate is unacceptable ($93.3$%). At high $\tau=0.85$, valid hit rate drops to $9.2$%.
- Calibrated threshold $\tau^* = 0.65$ achieves $62.5$% cache hit rate while safely rejecting adversarial out-of-scope near-misses.

</details>

### 🧩 Challenge 2 — Corpus deduplication and OOD prompt guardrail

> Deduplicate a corpus of 1,000 ticket texts by identifying chunk pairs with cosine similarity $\ge 0.95$.
> Then, fit a $k$-nearest-neighbor distance model on support embeddings to establish a calibrated 95th-percentile out-of-distribution (OOD) prompt guardrail.

<details><summary>💡 Hints</summary>

- Deduplication: compute full cosine similarity matrix $X X^T$, mask diagonal, and retain only unique chunks from duplicate equivalence classes.
- OOD Guardrail: fit `NearestNeighbors(n_neighbors=5, metric='euclidean')` on in-domain embeddings. Set OOD threshold at 95th percentile of in-domain distances.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- Deduplication eliminates 280 redundant chunks (reducing corpus size from 1,000 to 720 unique texts, saving 28% vector index storage and retrieval computation).
- The 95th percentile distance threshold ($0.632$) successfully intercepts 100% of synthetic out-of-domain prompts (physics, pizza recipes, history).

</details>

---

## 07 ☁️ · Scale on GCP: BigQuery ML Unsupervised

[Open the notebook](../07_scale_on_gcp_bigquery_ml_unsupervised.ipynb) (draft, never executed locally)

### 🧩 Challenge 1 — Cosine k-means on embeddings in SQL

> Train a BigQuery ML `KMEANS` model directly on 768-dimensional text embeddings generated by `AI.GENERATE_EMBEDDING`,
> setting `DISTANCE_TYPE = 'COSINE'` and `NUM_CLUSTERS = 5`. Verify cluster centroids with `ML.CENTROIDS`.

<details><summary>💡 Hints</summary>

- In standard SQL: `CREATE OR REPLACE MODEL `...` OPTIONS(MODEL_TYPE='KMEANS', NUM_CLUSTERS=5, DISTANCE_TYPE='COSINE') AS SELECT text_embedding FROM ...`.
- Inspect centroids using `ML.CENTROIDS(MODEL `...`)`.

</details>

### 🧩 Challenge 2 — Autoencoder anomaly detection in BigQuery ML

> Train a BigQuery ML `AUTOENCODER` model on unlabelled credit-card transactions, then detect anomalies using
> `ML.DETECT_ANOMALIES(MODEL `...`, STRUCT(0.02 AS contamination), TABLE `...`)`.

<details><summary>💡 Hints</summary>

- Model creation: `OPTIONS(MODEL_TYPE='AUTOENCODER', HIDDEN_UNITS=[16, 4, 16], ACTIVATION_FN='RELU')`.
- The evaluation returns reconstruction error per row and a boolean `is_anomaly` column based on the 2% contamination quantile.

</details>

---

## 🎯 Mini-project — Unsupervised Intent Discovery from Raw Prompts

> **Discover a customer-support intent taxonomy from raw, unlabelled chat transcripts, have an LLM label the clusters,
> consolidate them into organizational support queues, and document the entire pipeline.**
>
> Deliver four components:
> 1. **Data ingestion and embedding:** load synthetic chat logs with `ai_engineering_data.make_chat_logs()`, mask sensitive entities, and generate normalized MiniLM sentence embeddings.
> 2. **Clustering benchmark:** compare k-Means, GMM, and HDBSCAN across Silhouette score, Davies-Bouldin index, noise fraction, and ground-truth ARI ($\ge 0.65$).
> 3. **Taxonomy naming and queue consolidation:** extract core medoid examples for each cluster, query `learnkit.llm` (backed by the synthetic fixture `03_intent_naming.jsonl`) to assign human-readable intent names, and consolidate them into top-level queues.
> 4. **Diagnostic report & visualization:** save a two-panel PCA diagnostic plot comparing ground-truth distributions with discovered clusters under `learning/.cache/artifacts/03/mini_project_taxonomy.png`.

**Time:** about 3–4 hours. **Reference implementation:** [`solutions/mini_project_reference.py`](solutions/mini_project_reference.py).

### Rubric

Score each criterion from 1 to 4. A score of 15 or more out of 20 indicates comprehensive proficiency.

| Criterion | 🌱 1 · Getting started | 🌿 2 · Developing | 🌳 3 · Proficient | 🏆 4 · Exemplary |
| :--- | :--- | :--- | :--- | :--- |
| **Preprocessing & Embeddings** | Raw text clustered with simple bag-of-words without normalization | Masking applied or embeddings normalized, but missing entity masking for PII/orders | Entities masked with regex templates, embeddings unit-normalized, customer turns parsed cleanly | Quantifies information preserved vs masked, verifies embedding norms, handles empty or short transcripts |
| **Clustering Evaluation** | Single algorithm run with hardcoded cluster count | Two algorithms compared with a single metric | k-Means, GMM, and HDBSCAN compared across Silhouette, Davies-Bouldin, noise %, and ARI | Analyzes why HDBSCAN finds fine-grained sub-intents while k-Means finds macro-intents; documents metric limitations |
| **LLM Taxonomy Discovery** | Cluster centers named manually by inspection | Raw prompts passed to LLM without core-sample filtering | High-margin core examples extracted per cluster, named via structured JSON, consolidated into routing queues | Handles LLM formatting failures with automated repair prompts, validates schema, verifies 100% fixture coverage |
| **Diagnostic Reporting** | Terminal output only with no visualization | Basic 2D scatter plot without legend or comparison | Two-panel PCA comparison of ground-truth vs discovered clusters saved with `Agg` backend | High-resolution publication-quality figure with cluster medoid annotations and comprehensive markdown taxonomy report |
| **Operational Feasibility** | Pipeline requires internet access or paid APIs | Script runs locally but takes $> 2$ minutes | Runs completely offline via deterministic fixtures in $< 30$ seconds with strict reproducibility | Includes execution time analysis, memory requirements for production scaling, and cold-start guidelines |
