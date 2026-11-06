# 🧭 Lesson 06.1: Clustering — K-Means, DBSCAN & HDBSCAN

> **Theme:** Scikit-Learn — P3: Unsupervised & Decomposition


> ⏱️ **Estimated Time:** 25–35 mins | 📊 **Level:** Intermediate | 💰 **Cost:** 100% Free (Runs Locally via `uv`)

## 💡 Why This Matters

In real-world machine learning, subtle mistakes like fitting preprocessors before splitting data or optimizing the wrong decision threshold can silently ruin production accuracy. **Lesson 06.1: Clustering — K-Means, DBSCAN & HDBSCAN** gives you an intuitive, mathematical, and leakage-free blueprint using modern **Scikit-Learn 1.9** pipelines that you can trust in production.

## 🎯 Learning Objectives

By completing **Lesson 06.1: Clustering — K-Means, DBSCAN & HDBSCAN**, you will be able to:
1. **Understand the Core Architecture:** Explain the intuition, execution model, and real-world use cases behind **Lesson 06.1: Clustering — K-Means, DBSCAN & HDBSCAN**.
2. **Write Production-Grade Code:** Implement and run the complete working examples (`demo.py` / `demo.ipynb`) following best-practice guardrails.
3. **Diagnose & Optimize Performance:** Avoid common anti-patterns (such as data leakage, memory bottlenecks, or uncalibrated outputs) and validate results on held-out exercises.

## 🛠️ Required Resources & Prerequisites

- **Local Python Environment (100% Free — No Cloud Account Required):**
  - Python `3.11+` and `uv` virtual environment (`workshops/machine-learning/.venv/bin/python`).
  - Core packages pre-configured in `pyproject.toml`: `scikit-learn>=1.9`, `pandas`, `numpy`, `scipy`, and `matplotlib`.
- **Optional Cloud Deployment (Module 08 MLOps Only):**
  - A Google Cloud Project with **Vertex AI** enabled if deploying custom prediction containers.

---

## 1. Theoretical Foundations: Centroid Tessellation vs. Density Reachability

Unsupervised clustering partitions observations $X \in \mathbb{R}^{N \times p}$ into homogeneous groups without ground-truth labels. Two fundamentally different geometric paradigms govern modern clustering:

### A. K-Means (Lloyd's Algorithm & Voronoi Tessellations)
`KMeans` minimizes the **Within-Cluster Sum of Squares (WCSS / Inertia)** across $K$ centroids $\lbrace\mu_1, \dots, \mu_K\rbrace$:

$$\mathcal{J}_{\text{WCSS}}(\lbrace C_k, \mu_k\rbrace) = \sum_{k=1}^K \sum_{x_i \in C_k} \Vert x_i - \mu_k \Vert_2^2$$

Lloyd's Coordinate Descent alternates between two steps until convergence:
1. **Expectation (Assignment Step)**: Assign each point to its nearest Euclidean centroid: $c_i = \arg\min_k \Vert x_i - \mu_k\Vert_2^2$.
2. **Maximization (Update Step)**: Recompute each centroid as the sample mean of its assigned points: $\mu_k = \frac{1}{|C_k|}\sum_{x_i \in C_k} x_i$.

* **K-Means++ Initialization (`init="k-means++"`)**: Selects initial centroids with probability proportional to $D(x)^2$ (squared distance to the nearest already-chosen centroid), guaranteeing an $O(\log K)$-competitive approximation to the global optimum.
* **Geometric Limitation**: Because Euclidean distance spheres induce linear perpendicular bisectors (**Voronoi cells**), `KMeans` fails on non-convex manifolds (e.g., concentric rings, crescent moons) and has **no concept of noise**—every extreme outlier is forced into a cluster, dragging the centroid $\mu_k$ toward the outlier!

### B. Density-Based Clustering (`DBSCAN` & `HDBSCAN`)
Instead of assuming spherical blobs, **`DBSCAN`** defines clusters as contiguous regions of high point density separated by low-density voids:
* **Core Point**: Has at least `min_samples` points within radius $\varepsilon$ (`eps`).
* **Border Point**: Lies within $\varepsilon$ of a Core Point but has fewer than `min_samples` neighbors itself.
* **Noise Outlier (`label = -1`)**: Neither a Core nor a Border point—automatically rejected as noise!
* **Why `HDBSCAN` Beats `DBSCAN`**: Standard `DBSCAN` uses a single fixed radius `eps`, failing when clusters have **variable densities** (e.g., a tight urban cluster next to a sparse suburban cluster). **`HDBSCAN`** converts the space into a mutual-reachability distance graph, builds a Minimum Spanning Tree, and extracts the most stable flat clusters across *all possible* $\varepsilon$ scales simultaneously without requiring an `eps` hyperparameter!

```mermaid
flowchart TD
    DATA["Scaled Feature Matrix X<br/>(StandardScaler / RobustScaler)"] --> PARADIGM{"Cluster Topology &<br/>Outlier Presence?"}
    PARADIGM -->|"Convex / Isotropic Blobs<br/>Every row needs a segment"| KM["KMeans(n_clusters=K, init='k-means++')<br/>Voronoi Partitioning"]
    PARADIGM -->|"Non-Convex / Fixed Density<br/>+ Noise Rejection (-1)"| DB["DBSCAN(eps=r, min_samples=m)<br/>Epsilon-Ball Reachability"]
    PARADIGM -->|"Variable-Density Manifolds<br/>+ Hierarchical Stability"| HDB["HDBSCAN(min_cluster_size=M)<br/>Mutual Reachability MST"]

    KM & DB & HDB --> EVAL["Internal Validation & Persona Profiling<br/>(Silhouette Score, Davies-Bouldin Index)"]
```

---

## 2. Internal Cluster Validation Metrics (No Ground-Truth Labels)

1. **Silhouette Coefficient (`silhouette_score` $\in [-1, +1]$, Higher is Better)**:
   For each sample $i$, let $a(i)$ be the mean intra-cluster distance and $b(i)$ be the mean nearest-cluster distance:

   $$s(i) = \frac{b(i) - a(i)}{\max(a(i), b(i))}$$

2. **Davies-Bouldin Index (`davies_bouldin_score` $\in [0, \infty)$, Lower is Better)**:
   Measures the average worst-case ratio of within-cluster scatter to between-centroid separation.

---

## 3. Scikit-Learn Implementation Patterns

```python
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans, DBSCAN, HDBSCAN
from sklearn.metrics import silhouette_score, davies_bouldin_score

X_scaled = StandardScaler().fit_transform(X_raw)

# 1. K-Means with k-means++ initialization
kmeans = KMeans(n_clusters=4, init="k-means++", n_init=10, random_state=42).fit(X_scaled)

# 2. HDBSCAN with automatic variable-density scaling & noise probabilities
hdb = HDBSCAN(min_cluster_size=25, min_samples=10).fit(X_scaled)
non_noise = hdb.labels_ != -1
print("Clean Cluster Silhouette:", silhouette_score(X_scaled[non_noise], hdb.labels_[non_noise]))
```

---

## 4. Production Pitfalls & Engineering Best Practices

1. **Pitfall: Running Clustering on Unscaled Features**:
   * If `annual_spend` is in `[0, 50000]` and `visit_frequency` is in `[0, 1]`, Euclidean distance $\Vert x_i - x_j\Vert_2$ is 99.99% dominated by `annual_spend`. Always standardize or apply `RobustScaler` prior to `KMeans`, `DBSCAN`, or `HDBSCAN`.
2. **Pitfall: Evaluating `silhouette_score` on Non-Convex Manifolds or Including `-1` Noise**:
   * Standard Euclidean `silhouette_score` penalizes crescent/ring clusters because the Euclidean center of a ring lies in another cluster. Furthermore, always filter out noise (`labels != -1`) when computing cluster compactness for `DBSCAN`/`HDBSCAN`.

---

## Official Scikit-Learn Documentation References

> **Theme:** Scikit-Learn — P3: Unsupervised & Decomposition
### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **`BisectingKMeans`, `OPTICS` & `HDBSCAN` Negative Label Semantics**: Top-down hierarchical `BisectingKMeans(bisecting_strategy='biggest_inertia')` splits clusters recursively and scales faster than standard $k$-Means for large $k$. In `HDBSCAN`, negative labels encode distinct conditions: **`-1` = Noise outlier**, **`-2` = Infinite value (`±inf`)**, and **`-3` = Missing data (`NaN`)**. Moreover, Scikit-Learn's `min_samples` in `DBSCAN`/`HDBSCAN` **includes the core point itself** ($k =$ `min_samples` $- 1$).

### Official User Guide Links
- [Clustering (KMeans, BisectingKMeans, DBSCAN, OPTICS, HDBSCAN)](https://scikit-learn.org/stable/modules/clustering.html)

### Primary API Reference Links
- [`sklearn.cluster.KMeans`](https://scikit-learn.org/stable/modules/generated/sklearn.cluster.KMeans.html)
- [`sklearn.cluster.BisectingKMeans`](https://scikit-learn.org/stable/modules/generated/sklearn.cluster.BisectingKMeans.html)
- [`sklearn.cluster.DBSCAN`](https://scikit-learn.org/stable/modules/generated/sklearn.cluster.DBSCAN.html)
- [`sklearn.cluster.OPTICS`](https://scikit-learn.org/stable/modules/generated/sklearn.cluster.OPTICS.html)
- [`sklearn.cluster.HDBSCAN`](https://scikit-learn.org/stable/modules/generated/sklearn.cluster.HDBSCAN.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Demo of HDBSCAN clustering algorithm](https://scikit-learn.org/stable/auto_examples/cluster/plot_hdbscan.html)
- [Bisecting K-Means and Regular K-Means Performance Comparison](https://scikit-learn.org/stable/auto_examples/cluster/plot_bisect_kmeans.html)
