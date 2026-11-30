# 🧩 Folder 00 Challenges — Math for AI

> Every notebook ends with 🧩 challenges. This is where mathematical concepts become working code:
> each challenge asks you to implement a core primitive, prove an algebraic or geometric property,
> or verify numerical robustness from scratch.

**How to work on them**

1. Try each challenge on your own first (about 20–40 minutes each). Every mathematical foundation you need is in the notebook.
2. Check your work against the standalone reference solutions in [`solutions/`](solutions/).
3. Each solution script runs standalone, executes assertions to verify mathematical parity, selects `matplotlib.use("Agg")`, and exits 0.

---

## Overview and How to Run Reference Solutions

| Notebook | 🧩 Challenge 1 | 🧩 Challenge 2 | 🧩 Challenge 3 | Reference Solution |
| :---: | :--- | :--- | :--- | :---: |
| **01** | Batched pairwise cosine similarity | Causal multi-head attention (`einsum`) | Tensor broadcastability checker | [`01_solutions.py`](solutions/01_solutions.py) |
| **02** | Directional derivative & gradient dot | Numerical Jacobian matrix | Industrial relative error gradcheck | [`02_solutions.py`](solutions/02_solutions.py) |
| **03** | Jensen-Shannon Divergence (JSD) | Numerically stable log-softmax | Reverse KL policy optimization (RLHF) | [`03_solutions.py`](solutions/03_solutions.py) |
| **04** | Simulation-based power curve for LLM benchmark sizing | Step-down Holm-Bonferroni & sequential stopping | — | [`04_solutions.py`](solutions/04_solutions.py) |
| **05** | Halko–Martinsson–Tropp randomized SVD | Cosine similarity vs Euclidean distance on unit sphere | — | [`05_solutions.py`](solutions/05_solutions.py) |
| **06** | Stochastic rounding for low-precision quantization | Stable cross-entropy with label smoothing | — | [`06_solutions.py`](solutions/06_solutions.py) |
| **07** | Vectorized multi-tier token billing & scatter-add `GROUP BY` (`np.bincount`) | Zero-decompression `RLEColumn` kernel & Apache Arrow zero-copy validity verifier | — | [`07_solutions.py`](solutions/07_solutions.py) |
| **08** | Unbiased signed feature hashing & 5-seed CountSketch inner products | Textbook `(b, r)` banded S-curve (*stretch — not how Spark works*) vs. Spark OR-only `MinHashLSH` | — | [`08_solutions.py`](solutions/08_solutions.py) |
| **09** | Weighted parallel covariance (`weightCol` Chan merge) | Selective heavy-hitter salting & AQE skew-split planner | — | [`09_solutions.py`](solutions/09_solutions.py) |
| **🎯 Mini-Project** | **Unified Mathematical Foundations & Evaluation Engine** (AutoDiff + Information Theory + Paired Bootstrap FDR + LoRA SVD + Stable Numerics) | | | [`mini_project_reference.py`](solutions/mini_project_reference.py) |

```bash
cd learning
uv run --offline python 00-math-for-ai/challenges/solutions/01_solutions.py
uv run --offline python 00-math-for-ai/challenges/solutions/02_solutions.py
uv run --offline python 00-math-for-ai/challenges/solutions/03_solutions.py
uv run --offline python 00-math-for-ai/challenges/solutions/04_solutions.py
uv run --offline python 00-math-for-ai/challenges/solutions/05_solutions.py
uv run --offline python 00-math-for-ai/challenges/solutions/06_solutions.py
uv run --offline python 00-math-for-ai/challenges/solutions/07_solutions.py
uv run --offline python 00-math-for-ai/challenges/solutions/08_solutions.py
uv run --offline python 00-math-for-ai/challenges/solutions/09_solutions.py
uv run --offline python 00-math-for-ai/challenges/solutions/mini_project_reference.py
```

---

## 01 · Vectors, Matrices, and Shapes

- **Challenge 1: Batched Pairwise Cosine Similarity.** Implement an all-pairs cosine similarity matrix between $X \in \mathbb{R}^{M \times D}$ and $Y \in \mathbb{R}^{N \times D}$ in a single vectorized expression without loops.
- **Challenge 2: Causal Multi-Head Attention.** Implement multi-head scaled dot-product attention with lower-triangular causal masking from scratch using `np.einsum`.
- **Challenge 3: Broadcastability Checker.** Write `assert_broadcastable(shape_a, shape_b)` following NumPy / PyTorch broadcasting rules.

---

## 02 · Calculus for Learning

- **Challenge 1: Directional Derivative & Gradient Dot Product.** Implement $D_v f(x)$ and verify that $D_v f(x) = \nabla f(x) \cdot v$ for arbitrary unit direction vectors.
- **Challenge 2: Numerical Jacobian Matrix.** Compute the $m \times n$ Jacobian matrix for vector-valued functions $F: \mathbb{R}^n \to \mathbb{R}^m$ and verify on linear maps.
- **Challenge 3: Industrial Relative Error Gradient Check.** Implement the relative error metric $\Vert g_{\text{analytical}} - g_{\text{numerical}}\Vert_2 / \max(\Vert g_{\text{analytical}}\Vert_2 + \Vert g_{\text{numerical}}\Vert_2, 10^{-8})$ and verify $< 10^{-7}$ precision.

---

## 03 · Probability and Information

- **Challenge 1: Jensen-Shannon Divergence (JSD).** Implement JSD in bits, prove symmetry and $[0, 1]$ boundedness, and verify parity with `scipy.spatial.distance.jensenshannon`.
- **Challenge 2: Numerically Stable Log-Softmax.** Implement `log_softmax` with the LogSumExp trick handling extreme logits exceeding $10^4$ without underflow.
- **Challenge 3: Reverse KL Policy Optimization (RLHF / DPO).** Compute the closed-form optimal policy $Q^*$ maximizing $\mathbb{E}_{Q}[r] - \beta D_{\text{KL}}(Q \Vert P_{\text{ref}})$ and observe selective mode-seeking behavior.

---

## 04 · Statistics for Evaluation

- **Challenge 1: Simulation-Based Power Curve for LLM Benchmark Sizing.** Implement a Monte Carlo power simulator to evaluate test power across effect sizes $\delta \in [0.02, 0.08]$ and benchmark sizes $n \in [50, 800]$, proving that smaller gains require geometrically larger test sets to reach 80% power.
- **Challenge 2: Step-Down Holm-Bonferroni Correction & Sequential Stopping.** Implement the step-down Holm-Bonferroni procedure to control FWER with strictly greater power than standard Bonferroni, and simulate how repeated "peeking" without alpha-spending inflates false discovery rates from 5% to over 18%.

---

## 05 · Linear Algebra for Embeddings

- **Challenge 1: Halko–Martinsson–Tropp Randomized SVD.** Implement randomized SVD using random Gaussian projections and QR orthonormalization, verifying that the rank-$r$ approximation matches deterministic SVD within 2% relative Frobenius error in a fraction of the compute time.
- **Challenge 2: Cosine Similarity vs Euclidean Distance on the Unit Hypersphere.** Prove and verify that for $L_2$-normalized vectors, $\Vert u - v\Vert_2^2 = 2 - 2 \cos(u, v)$ holds to machine precision, and prove that top-$k$ nearest-neighbor retrieval by cosine similarity yields an identical ranking to Euclidean distance.

---

## 06 · Numerics and Precision

- **Challenge 1: Stochastic Rounding for Low-Precision Weights.** Implement stochastic rounding to quantization step $\epsilon$, prove that $\mathbb{E}[\text{round}_{\text{stochastic}}(x)] = x$ (unbiased estimator), and demonstrate that accumulating 5,000 tiny gradient updates avoids the swamping disaster where round-to-nearest loses 100% of progress.
- **Challenge 2: Stable Multi-Class Cross-Entropy with Label Smoothing.** Implement cross-entropy with label smoothing $\alpha = 0.15$ using only `logsumexp`, proving that loss values remain strictly finite even on extreme logits, and verifying parity against `torch.nn.CrossEntropyLoss(label_smoothing=0.15)`.

---

## 07 · Vectorized vs. Row-Based Processing

- **Challenge 1: Vectorized Multi-Tier Token Billing & Scatter-Add `GROUP BY` (`np.bincount`).** Implement piecewise multi-tier LLM request pricing (`np.select`) and per-tenant aggregation (`np.bincount(tenant_ids, weights=...)`) with zero Python loops and zero `dict` accumulators, verifying exact parity against both a row-by-row `dict` loop and `pandas.DataFrame.groupby`.
- **Challenge 2: Zero-Decompression `RLEColumn` Kernel & Apache Arrow Zero-Copy Verifier.** Evaluate masked weighted sums directly on compressed `(run_values, run_lengths)` arrays in $O(R)$ runs without expanding $O(N)$ elements, and verify zero-copy memory sharing (`np.shares_memory` with `zero_copy_only=True`) plus LSB 1-bit validity bitmap byte parity against `pyarrow.Array.buffers()[0]`.

---

## 08 · Hashing and Similarity Sketches

- **Challenge 1: Unbiased Signed Feature-Hashing Inner-Product Estimator & Multi-Seed CountSketch.** Prove empirically across sparse high-dimensional vectors that unsigned feature hashing (`alternate_sign=False`) introduces positive inner-product bias under collisions while signed `MurmurHash3_x86_32` (`alternate_sign=True`) is unbiased ($\mathbb{E}[\langle \phi(u), \phi(v) \rangle] = \langle u, v \rangle$) with variance scaling as $O(1/\text{numFeatures})$, and verify that taking the median across $5$ independent hash seeds reduces outlier error.
- **Challenge 2 (Stretch — *not how Spark works*): Textbook `(b, r)` Banded S-Curve vs. Spark's OR-Only `MinHashLSH`.** Implement a classic textbook `(b, r)` AND-then-OR banded MinHash index ($k = b \cdot r$ hashes split into $b = 20$ bands of $r = 5$ rows, yielding the S-curve $1 - (1 - J^r)^b$ — **explicitly note: this `(b, r)` banding is *not how Spark works*; Spark ML hashes one value per table with OR-only amplification $1 - (1 - J)^L$ and prunes false candidates via exact Jaccard distance in `approxSimilarityJoin`**), verify simulated rates within $3\sigma$, and compare candidate volume against Spark's OR-only $L = 5$ pipeline.

---

## 09 · Distributed Aggregation and Parallelism

- **Challenge 1: Weighted Parallel Covariance (`weightCol` Chan Merge).** Generalize Chan's parallel `(count, mean, M2)` merge to positive reliability/frequency weights $w_i > 0$ and cross-covariance $\mathbf{C}_{XY, AB} = \mathbf{C}_{XY, A} + \mathbf{C}_{XY, B} + \frac{W_A W_B}{W_A + W_B}(\bar{\mathbf{x}}_B - \bar{\mathbf{x}}_A)(\bar{\mathbf{y}}_B - \bar{\mathbf{y}}_A)^\top$ (mirroring `Summarizer` with `weightCol`), verifying `rtol=1e-12` parity against `np.cov(..., aweights=w, ddof=0)` across uneven partitions.
- **Challenge 2: Selective Heavy-Hitter Salting & AQE Skew-Split Planner.** Implement selective hot-key salting—salting only heavy-hitter keys across $S = 16$ buckets while leaving long-tail keys unsalted at $s = 0$, saving over 93% right-table replication bloat—and pair it with a Spark 4.x AQE skew-join splitter (`> 256 MB` and `> 5x` median, splitting toward `max(advisory, mean(non_skewed))`) and `parallelismFirst` coalescer.

---

## 🎯 Mini-Project — Unified Mathematical Foundations & Evaluation Engine

**Brief:** Build an end-to-end, unified mathematical engine that connects all foundational concepts into a coherent, production-grade toolkit:
1. **AutoDiff Scalar Engine:** Build a scalar value node with dynamic DAG construction, reverse-mode backpropagation, and gradient verification.
2. **Information-Theoretic Analyzer:** Compute Shannon entropy and asymmetric KL divergence $D_{\text{KL}}(P \Vert Q)$.
3. **Statistical Evaluation & FDR Engine:** Evaluate candidate prompt variants using paired bootstrap 95% confidence intervals and multi-testing Benjamini–Hochberg False Discovery Rate control.
4. **LoRA Low-Rank Decomposition:** Factorize linear weight matrices into rank-$r$ adapter matrices $B$ and $A$ using truncated SVD with Frobenius energy tracking.
5. **Numerically Safe Softmax Layer:** Process extreme attention logits without overflow or NaN divergence.

**Reference Solution:** Run `uv run --offline python 00-math-for-ai/challenges/solutions/mini_project_reference.py`.
