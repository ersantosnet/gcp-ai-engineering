# 03 · Unsupervised Learning

> **Core question:** *What structure exists in data when nobody gave us labels — and how do we discover, evaluate, and use it in production AI systems?*

> [!WARNING]
> **NotebookLM Grounding Unavailable (partial):** new NotebookLM queries could not be run while this folder was built (the NotebookLM CLI could not authenticate). Tier 1 facts below come from answers fetched during planning; everything else falls back to Tier 2 (official documentation and papers, linked inline) and Tier 3 (pre-training memory, checked by executable assertions in the notebooks). Run `notebooklm login` to restore Tier 1 grounding.

**Status:** ✅ Complete — 7 notebooks (three ⚡ express, one ☁️) · last verified 2026-10-18 · [roadmap §5](../roadmap.md#folder-03-unsupervised-learning)

## The idea in 60 seconds

Supervised learning requires costly human labels. Unsupervised learning discovers the geometry, groupings, and low-dimensional manifolds already hiding in data. Every method in this folder answers one of three fundamental questions:

- **Grouping:** which points belong together? Distance-based partitions ($k$-means), continuous density basins (DBSCAN, HDBSCAN), or probabilistic mixture components (Gaussian Mixture Models).
- **Compression & Projection:** what are the principal directions of variance? Linear orthogonal axes (PCA, SVD) or non-linear local neighborhood preservation (t-SNE, UMAP).
- **Novelty & Anomaly:** does this input look like the data we have seen before? Ellipsoidal Mahalanobis contours, local density anomalies (LOF), or recursive isolation trees (Isolation Forest).

In this folder you:
- Build $k$-means, k-means++, DBSCAN, Gaussian Mixture EM, SVD-based PCA, Isolation Forest, and NMF multiplicative updates from scratch, proving mathematical equivalence against scikit-learn.
- Master evaluation without ground truth: silhouette coefficients, Davies-Bouldin, BIC/AIC model selection, and neighborhood trustworthiness $T(k)$.
- Deploy unsupervised workflows directly into AI engineering architectures: building vector database inverted file indexes (IVF), optimizing semantic cache thresholds, eliminating redundant RAG chunks, filtering out-of-distribution prompts, and discovering user intent taxonomies from unlabelled chat logs.

## Concept map

```mermaid
flowchart LR
    A["01 ⚡ k-Means from scratch & IVF index"] --> B["02 Density, hierarchical, GMM"]
    A --> C["03 ⚡ Dimensionality reduction: PCA, t-SNE, UMAP"]
    B --> D["04 Anomaly & novelty detection"]
    C --> D
    C --> E["05 Topic discovery on text: NMF & LDA"]
    D --> F["06 ⚡ Unsupervised for AI Engineers"]
    E --> F
    F --> G["07 ☁️ Scale on GCP: BigQuery ML"]
    F --> H["🎯 Mini-project: Unsupervised Intent Discovery"]
```

## Why an AI engineer cares

1. **Vector search at scale relies on $k$-means partitioning.**
   - In production vector databases (and BigQuery vector search with `INDEX_TYPE='IVF'`), brute-force nearest-neighbor scan over millions of 768-dimensional embeddings is too slow and expensive.
   - An Inverted File index (IVF) clusters embedding vectors into $K$ centroids using $k$-means. At query time, only vectors belonging to the $n_{\text{probe}}$ nearest centroids are inspected, delivering a **$10\times$–$50\times$ speedup** at $> 95$% recall@10.
2. **Semantic caching cuts LLM latency and API bills.**
   - Repeated queries in production customer-support systems waste money. Storing prompt embeddings in a semantic cache intercepts paraphrases before touching an LLM.
   - In notebook 06, calibrating the cosine similarity threshold $\tau^* = 0.65$ captures valid customer paraphrases while reliably rejecting adversarial near-miss queries, reducing LLM calls by over 30%.
3. **Out-of-distribution (OOD) guardrails stop catastrophic failures.**
   - An LLM prompt router trained on billing and technical support will hallucinate or degrade when hit with poetry generation, code synthesis, or adversarial injection.
   - Distance-to-nearest-neighbor in embedding space (notebook 04 & 06) serves as an instant $< 1$ ms guardrail that flags out-of-domain requests before execution.
4. **Automated taxonomy discovery from raw production logs.**
   - Unlabelled customer transcripts conceal shifting user intents and emerging bug categories. Clustering normalized embeddings with HDBSCAN and prompting an LLM on cluster medoids creates an automated, living intent taxonomy without manual tagging.

## Notebooks

| # | Notebook | What you build | ⏱️ Time | FAST_MODE CPU run | Prerequisites |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 ⚡ | [`01_kmeans_from_scratch.ipynb`](01_kmeans_from_scratch.ipynb) | Lloyd's algorithm, $k$-means++ seeding, inertia elbow, silhouette from scratch, and a mini IVF vector index | 60 min | ≈ 2 min | NumPy, Euclidean geometry |
| 2 | [`02_density_hierarchical_and_probabilistic_clustering.ipynb`](02_density_hierarchical_and_probabilistic_clustering.ipynb) | DBSCAN BFS expansion, HDBSCAN variable density, hierarchical linkage dendrograms, and GMM EM from scratch | 75 min | ≈ 2.5 min | Notebook 01 |
| 3 ⚡ | [`03_dimensionality_reduction_pca_tsne_umap.ipynb`](03_dimensionality_reduction_pca_tsne_umap.ipynb) | PCA via SVD with sign alignment, eigenfaces reconstruction, Kernel PCA, and t-SNE / UMAP trustworthiness | 75 min | ≈ 2 min | Linear algebra (SVD) |
| 4 | [`04_anomaly_and_novelty_detection.ipynb`](04_anomaly_and_novelty_detection.ipynb) | Mahalanobis distance, Isolation Forest from scratch, LOF novelty detection, and calibrated multi-model ensembles | 75 min | ≈ 2 min | Notebooks 01, 03 |
| 5 | [`05_topic_discovery_on_text.ipynb`](05_topic_discovery_on_text.ipynb) | Multiplicative NMF, Latent Dirichlet Allocation (LDA), BERTopic-style c-TF-IDF, and NPMI topic coherence | 75 min | ≈ 2.5 min | Notebooks 01, 03 |
| 6 ⚡ | [`06_unsupervised_learning_for_ai_engineers.ipynb`](06_unsupervised_learning_for_ai_engineers.ipynb) | Semantic cache threshold calibration, RAG chunk deduplication, OOD prompt guardrails, and LLM intent discovery | 75 min | ≈ 2 min | Notebooks 01, 03, 04 |
| 7 ☁️ | [`07_scale_on_gcp_bigquery_ml_unsupervised.ipynb`](07_scale_on_gcp_bigquery_ml_unsupervised.ipynb) | BigQuery ML `KMEANS` with `DISTANCE_TYPE='COSINE'`, embedding clustering, PCA, and `AUTOENCODER` anomaly detection in SQL | 60 min | — (cloud draft) | GCP billing project |

⚡ = express path (Notebooks 01, 03, and 06: tell the complete unsupervised learning story in ≈ 40% of the time — each runs standalone). ☁️ = optional Google Cloud notebook (needs a billing-enabled sandbox project).

**🎯 Mini-project:** see [`challenges/README.md`](challenges/README.md).

## How to run

```bash
cd learning
uv sync --group embeddings       # or: uv sync --all-groups
uv run --group dev jupyter lab --ip 127.0.0.1 --port 8888 --no-browser   # open http://localhost:8888
```

`FAST_MODE=1` (default) keeps every notebook under 3 minutes on CPU; `FAST_MODE=0` runs full sweeps and multi-seed evaluations.

## Glossary

| Term | Meaning |
| :--- | :--- |
| **$k$-Means** | An iterative partitioning algorithm that minimizes inertia (within-cluster sum of squared Euclidean distances). |
| **$k$-Means++** | A seeding algorithm that samples initial centroids with probability proportional to squared distance from existing centers ($D^2$ weighting), guaranteeing $O(\log k)$ competitive inertia. |
| **Inertia** | The sum of squared Euclidean distances from each data point to its assigned centroid: $\sum_{i} \Vert x_i - \mu_{c(i)}\Vert^2$. |
| **Silhouette Score** | Metric measuring how well separated clusters are: $(b - a) / \max(a, b)$, where $a$ is intra-cluster distance and $b$ is nearest-neighbor-cluster distance. Bounded in $[-1, 1]$. |
| **Core Point** | In DBSCAN, a point that contains at least `min_samples` within distance $\epsilon$ (including itself). |
| **PCA** | Principal Component Analysis: an orthogonal linear transformation that projects data onto directions of maximal variance via SVD ($X_c = U S V^T$). |
| **Trustworthiness** | Metric $T(k) \in [0, 1]$ measuring the degree to which a dimensionality reduction mapping avoids introducing false neighboring points. |
| **Isolation Forest** | An unsupervised tree ensemble that isolates anomalies near the root of random binary partitions, scoring samples by expected path length. |
| **NMF** | Non-Negative Matrix Factorization ($X \approx W H$ with $W, H \ge 0$), decomposing non-negative features into additive, interpretable parts. |
| **Semantic Cache** | A caching layer that stores embeddings of prompt-response pairs and fulfills subsequent semantically similar queries when cosine similarity $\ge \tau^*$. |

## Common misconceptions

- ❌ "k-Means works well on any cluster shape as long as clusters are separated" → ✅ $k$-means assumes spherical, equal-variance clusters; on anisotropic ellipsoids or non-convex crescents (two moons), $k$-means cuts clusters incorrectly regardless of $k$ (Notebooks 01, 02).
- ❌ "You can read cluster sizes and distances directly from a 2D t-SNE plot" → ✅ t-SNE adapts to local density, expanding tight clusters and contracting loose ones; distance between distant clusters in a t-SNE projection is arbitrary and depends on perplexity (Notebook 03).
- ❌ "Standardizing features before PCA is optional" → ✅ When features have different units or variances, the unscaled feature with the largest numerical spread dominates the first principal component, masking true variance (Notebook 03).
- ❌ "An anomaly detector trained on clean data works as an outlier detector" → ✅ Novelty detectors assume clean training data; when contaminated with outliers, covariance and density estimates warp unless robust estimators (Minimum Covariance Determinant, Isolation Forest) are used (Notebook 04).

## Data and model licenses

| Asset | Used in | Source | License |
| :--- | :--- | :--- | :--- |
| Optical Recognition of Handwritten Digits (`load_digits`) | 01, 03, 🧩 01, 🧩 03 | UCI (Alpaydin & Kaynak, 1998), bundled with scikit-learn | CC BY 4.0 |
| Olivetti Faces (`fetch_olivetti_faces`) | 03 | AT&T Laboratories Cambridge | Free for non-commercial use |
| 20 Newsgroups (`fetch_20newsgroups`) | 01, 04, 05, 🧩 05 | Mitchell (1997), bundled with scikit-learn | Public / Open |
| Support Tickets & Chat Transcripts | 02, 03, 04, 06, 🧩 06, 🎯 | Generated by `learnkit.data.make_support_tickets` & `ai_engineering_data.py` | Same as repository |
| Synthetic LLM Fixture (`shared/fixtures/llm/03_intent_naming.jsonl`) | 06, 🧩 06, 🎯 | Generated deterministically by `make_03_intent_naming.py` | Same as repository |
| SentenceTransformer `all-MiniLM-L6-v2` | 02, 03, 04, 05, 06, 🎯 | Hugging Face (`sentence-transformers/all-MiniLM-L6-v2`) | Apache 2.0 |

## Official Documentation Links (Scikit-Learn & BigQuery ML)

| Topic | Official documentation | Notebook |
| :--- | :--- | :---: |
| $k$-Means & Silhouette | [Clustering User Guide](https://scikit-learn.org/stable/modules/clustering.html#k-means) · [`KMeans`](https://scikit-learn.org/stable/modules/generated/sklearn.cluster.KMeans.html) · [`silhouette_score`](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.silhouette_score.html) | 01 |
| Density & Mixtures | [DBSCAN](https://scikit-learn.org/stable/modules/clustering.html#dbscan) · [`HDBSCAN`](https://scikit-learn.org/stable/modules/generated/sklearn.cluster.HDBSCAN.html) · [`GaussianMixture`](https://scikit-learn.org/stable/modules/generated/sklearn.mixture.GaussianMixture.html) | 02 |
| Dimensionality Reduction | [Decomposition User Guide](https://scikit-learn.org/stable/modules/decomposition.html#pca) · [`PCA`](https://scikit-learn.org/stable/modules/generated/sklearn.decomposition.PCA.html) · [`TSNE`](https://scikit-learn.org/stable/modules/generated/sklearn.manifold.TSNE.html) · [`trustworthiness`](https://scikit-learn.org/stable/modules/generated/sklearn.manifold.trustworthiness.html) | 03 |
| Anomaly Detection | [Novelty and Outlier Detection](https://scikit-learn.org/stable/modules/outlier_detection.html) · [`IsolationForest`](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.IsolationForest.html) · [`LocalOutlierFactor`](https://scikit-learn.org/stable/modules/generated/sklearn.neighbors.LocalOutlierFactor.html) | 04 |
| Topic Models | [NMF](https://scikit-learn.org/stable/modules/decomposition.html#nmf) · [`LatentDirichletAllocation`](https://scikit-learn.org/stable/modules/generated/sklearn.decomposition.LatentDirichletAllocation.html) | 05 |
| BigQuery ML Clustering & Anomaly | [BigQuery ML KMEANS](https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-kmeans) · [BigQuery ML AUTOENCODER](https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-autoencoder) | 07 ☁️ |

## Grounding

| Tier | Source | What it grounds |
| :--- | :--- | :--- |
| Tier 1 | NotebookLM `Scikit-Learn: Unsupervised Learning & Decomposition` (`2f1e3943-ddf9-4bd4-96df-30aa7fb29d3d`) | $k$-Means, Mini-Batch $k$-means, silhouette analysis, DBSCAN core point geometry, HDBSCAN cluster hierarchies, GMM full/diagonal covariances, PCA SVD-flip convention, IncrementalPCA batch fitting, KernelPCA, t-SNE perplexity guidelines, Isolation Forest BST path length scaling, and NMF beta-divergence updates (01, 02, 03, 04, 05) |
| Tier 1 | NotebookLM `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` (`12841aa1-4b61-4955-9146-ed32fafadf02`) | BigQuery ML `KMEANS` syntax, `DISTANCE_TYPE='COSINE'`, `ML.CENTROIDS`, `ML.PREDICT`, BigQuery Vector Search IVF index structure, and `AUTOENCODER` anomaly detection (01 IVF section, 07 ☁️) |
| Tier 1 | NotebookLM `Gemini Enterprise Agent Platform — P1` (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825`) | Agent evaluation failure clustering, task success loss taxonomy, and automated intent discovery in agentic systems (06, 🎯) |
| Tier 2 | Official Documentation (table above) & Installed Libraries | Exact API signatures and execution behavior in scikit-learn 1.9.1, SciPy 1.18, and NumPy 2.5.3 |
| Tier 3 | Pre-training memory | Pedagogical intuition, analogies ("islands in fog", "flashlight angle"), and diagnostic visualization formatting |

## Go deeper in this repository

- [`../02-supervised-learning/`](../02-supervised-learning/) — train a supervised router on intents discovered here.
- [`workshops/machine-learning/`](../../workshops/machine-learning/) — clustering, decomposition, and anomaly benchmarks.
- [`workshops/bigquery-ai-ml-bigframes/`](../../workshops/bigquery-ai-ml-bigframes/) — enterprise BQML clustering and vector search.
