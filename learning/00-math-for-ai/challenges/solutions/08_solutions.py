# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Solutions to the challenges of 08_hashing_and_similarity_sketches.ipynb.

Run from learning/: uv run --offline python 00-math-for-ai/challenges/solutions/08_solutions.py
"""

from __future__ import annotations

import math

import learnkit  # noqa: I001
import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04 & Q13)

import matplotlib.pyplot as plt  # noqa: E402, I001
import numpy as np  # noqa: E402, I001
from sklearn.feature_extraction import FeatureHasher  # noqa: E402, I001
from sklearn.utils import murmurhash3_32  # noqa: E402, I001

SPARK_HASH_PRIME = 2_038_074_743


# --------------------------------------------------------------------------------------------
# Challenge 1 — Unbiased Signed Feature Hashing & Multi-Seed CountSketch Inner Products
# --------------------------------------------------------------------------------------------
def hash_sparse_vector(
    indices: np.ndarray,
    values: np.ndarray,
    n_features: int,
    *,
    seed: int = 0,
    alternate_sign: bool = True,
) -> np.ndarray:
    """Hash a sparse vector (indices, values) into n_features buckets using MurmurHash3_x86_32."""
    out = np.zeros(n_features, dtype=np.float64)
    for idx, val in zip(indices, values, strict=True):
        h = murmurhash3_32(f"f_{int(idx)}", seed=seed, positive=False)
        bucket = abs(h) % n_features
        sign = (-1.0 if h < 0 else 1.0) if alternate_sign else 1.0
        out[bucket] += sign * float(val)
    return out


def countsketch_median_dot(
    u_idx: np.ndarray,
    u_val: np.ndarray,
    v_idx: np.ndarray,
    v_val: np.ndarray,
    n_features: int,
    num_seeds: int = 5,
    base_seed: int = 100,
) -> float:
    """Estimate <u, v> via the median of num_seeds independent signed MurmurHash3 sketches."""
    estimates = [
        float(
            np.dot(
                hash_sparse_vector(u_idx, u_val, n_features, seed=base_seed + s, alternate_sign=True),
                hash_sparse_vector(v_idx, v_val, n_features, seed=base_seed + s, alternate_sign=True),
            )
        )
        for s in range(num_seeds)
    ]
    return float(np.median(estimates))


def challenge_1() -> tuple[tuple[int, ...], list[float], list[float]]:
    """Verify signed vs unsigned inner-product bias, O(1/m) variance, and 5-seed median sketch."""
    print("--- Running Challenge 1: Signed Feature Hashing & Multi-Seed CountSketch ---")
    local_rng = np.random.default_rng(42)

    # 1. Exact parity check against scikit-learn FeatureHasher (both modes)
    idx_demo = np.array([3, 17, 42, 99, 512], dtype=np.int64)
    val_demo = np.array([1.5, -0.8, 2.25, 4.0, -1.1], dtype=np.float64)
    dict_demo = [{f"f_{int(i)}": float(v) for i, v in zip(idx_demo, val_demo, strict=True)}]
    for alt in (True, False):
        sk_vec = FeatureHasher(n_features=64, input_type="dict", alternate_sign=alt).transform(dict_demo).toarray()[0]
        our_vec = hash_sparse_vector(idx_demo, val_demo, 64, seed=0, alternate_sign=alt)
        learnkit.assert_close(our_vec, sk_vec, atol=1e-12, name=f"FeatureHasher parity (alternate_sign={alt})")

    # 2. Construct two positive sparse vectors in R^4000 with known exact inner product
    u_idx = np.arange(0, 180, dtype=np.int64)
    v_idx = np.arange(120, 300, dtype=np.int64)  # 60 shared active coordinates (120..179)
    u_val = local_rng.uniform(0.5, 2.0, size=u_idx.size)
    v_val = local_rng.uniform(0.5, 2.0, size=v_idx.size)
    exact_dot = float(np.dot(u_val[120:], v_val[:60]))

    n_seeds = 120 if learnkit.FAST_MODE else 300
    bucket_sizes = (64, 256, 1024)
    signed_stds: list[float] = []
    unsigned_biases: list[float] = []

    for m_buckets in bucket_sizes:
        signed_dots = np.empty(n_seeds, dtype=np.float64)
        unsigned_dots = np.empty(n_seeds, dtype=np.float64)
        for s in range(n_seeds):
            hu_s = hash_sparse_vector(u_idx, u_val, m_buckets, seed=s, alternate_sign=True)
            hv_s = hash_sparse_vector(v_idx, v_val, m_buckets, seed=s, alternate_sign=True)
            signed_dots[s] = float(np.dot(hu_s, hv_s))

            hu_u = hash_sparse_vector(u_idx, u_val, m_buckets, seed=s, alternate_sign=False)
            hv_u = hash_sparse_vector(v_idx, v_val, m_buckets, seed=s, alternate_sign=False)
            unsigned_dots[s] = float(np.dot(hu_u, hv_u))

        signed_bias = float(np.mean(signed_dots) - exact_dot)
        signed_std = float(np.std(signed_dots, ddof=1))
        unsigned_bias = float(np.mean(unsigned_dots) - exact_dot)
        signed_stds.append(signed_std)
        unsigned_biases.append(unsigned_bias)

        # Signed hashing is unbiased within 3 standard errors of the mean
        three_se = 3.0 * signed_std / math.sqrt(n_seeds)
        learnkit.check(
            abs(signed_bias) < three_se,
            f"m={m_buckets:4d}: signed bias {signed_bias:+.3f} within 3*SE ({three_se:.3f})",
        )
        print(
            f"m={m_buckets:4d} | exact={exact_dot:.2f} | "
            f"unsigned mean bias={unsigned_bias:+7.2f} | signed mean bias={signed_bias:+6.3f} (std={signed_std:.2f})"
        )

    learnkit.check(
        unsigned_biases[0] > 50.0,
        f"Unsigned hashing at m=64 shows strong positive collision bias (+{unsigned_biases[0]:.1f})",
    )
    learnkit.check(
        signed_stds[2] < signed_stds[1] < signed_stds[0],
        "Signed inner-product standard deviation shrinks monotonically as numFeatures grows",
    )

    # 3. Verify 5-seed CountSketch median beats single-seed MAE at m=128
    n_pairs = 40 if learnkit.FAST_MODE else 100
    single_errs, median_errs = [], []
    for p in range(n_pairs):
        single_est = float(
            np.dot(
                hash_sparse_vector(u_idx, u_val, 128, seed=1_000 + p, alternate_sign=True),
                hash_sparse_vector(v_idx, v_val, 128, seed=1_000 + p, alternate_sign=True),
            )
        )
        med_est = countsketch_median_dot(
            u_idx,
            u_val,
            v_idx,
            v_val,
            n_features=128,
            num_seeds=5,
            base_seed=5_000 + 5 * p,
        )
        single_errs.append(abs(single_est - exact_dot))
        median_errs.append(abs(med_est - exact_dot))
    mae_single = float(np.mean(single_errs))
    mae_median = float(np.mean(median_errs))
    learnkit.check(
        mae_median < mae_single,
        f"5-seed CountSketch median MAE ({mae_median:.2f}) < single-seed MAE ({mae_single:.2f})",
    )
    print("✅ Challenge 1 solved: Unbiased signed hashing & 5-seed CountSketch verified")
    return bucket_sizes, signed_stds, unsigned_biases


# --------------------------------------------------------------------------------------------
# Challenge 2 (Stretch — NOT how Spark works) — Textbook (b, r) Banding vs Spark OR-Only LSH
# --------------------------------------------------------------------------------------------
def minhash_matrix(sets: list[np.ndarray], num_hashes: int, local_rng: np.random.Generator) -> np.ndarray:
    """Compute (len(sets), num_hashes) universal MinHash signatures."""
    a = local_rng.integers(1, SPARK_HASH_PRIME, size=(num_hashes, 1), dtype=np.int64)
    b = local_rng.integers(0, SPARK_HASH_PRIME, size=(num_hashes, 1), dtype=np.int64)
    out = np.empty((len(sets), num_hashes), dtype=np.int64)
    for idx, arr in enumerate(sets):
        if arr.size == 0:
            raise ValueError("requirement failed: Must have at least 1 non zero entry")
        mixed = murmurhash3_32(arr.astype(np.int32), seed=42, positive=True).astype(np.int64) % SPARK_HASH_PRIME
        out[idx] = (((1 + mixed[np.newaxis, :]) * a + b) % SPARK_HASH_PRIME).min(axis=1)
    return out


def banded_s_curve_candidate_rate(
    set_a: np.ndarray,
    set_b: np.ndarray,
    bands: int,
    rows_per_band: int,
    n_trials: int,
    local_rng: np.random.Generator,
) -> float:
    """Simulate textbook (b, r) AND-then-OR banding (NOTE: NOT how Spark MinHashLSH works!)."""
    total_hashes = bands * rows_per_band
    sigs = minhash_matrix([set_a, set_b], num_hashes=n_trials * total_hashes, local_rng=local_rng)
    eq = (sigs[0] == sigs[1]).reshape(n_trials, bands, rows_per_band)
    # AND within each band (all r rows match), OR across the b bands (at least 1 band matches)
    band_hits = np.all(eq, axis=2)
    return float(np.mean(np.any(band_hits, axis=1)))


def challenge_2(
    bucket_sizes: tuple[int, ...],
    signed_stds: list[float],
    unsigned_biases: list[float],
) -> None:
    """Compare textbook (b=20, r=5) S-curve (not how Spark works) vs Spark OR-only L=5."""
    print("\n--- Running Challenge 2 (Stretch — NOT how Spark works): (b, r) S-Curve vs Spark OR-Only ---")
    print("Note: Textbook (b, r) AND-banding is NOT how Spark works; Spark ML uses r=1 OR-only + exact distance pruning.")
    local_rng = np.random.default_rng(7)
    bands, rows = 20, 5
    spark_l = 5
    n_trials = 1_200 if learnkit.FAST_MODE else 4_000
    base_m = 200

    j_targets = (0.20, 0.30, 0.55, 0.75, 0.90)
    for j_req in j_targets:
        overlap = int(round(2 * base_m * j_req / (1.0 + j_req)))
        j_exact = overlap / (2 * base_m - overlap)
        set_a = np.arange(0, base_m, dtype=np.int64)
        set_b = np.arange(base_m - overlap, 2 * base_m - overlap, dtype=np.int64)

        emp_banded = banded_s_curve_candidate_rate(set_a, set_b, bands, rows, n_trials, local_rng)
        theo_banded = 1.0 - (1.0 - j_exact**rows) ** bands
        tol_banded = max(3.0 * math.sqrt(theo_banded * (1.0 - theo_banded) / n_trials), 0.006)
        learnkit.assert_close(
            emp_banded,
            theo_banded,
            atol=tol_banded,
            rtol=0.0,
            name=f"Textbook (b={bands}, r={rows}) S-curve at J={j_exact:.3f}",
        )

        # Contrast with Spark's actual r=1 OR-only candidate rate at L=5
        emp_spark_or = banded_s_curve_candidate_rate(set_a, set_b, spark_l, 1, n_trials, local_rng)
        theo_spark_or = 1.0 - (1.0 - j_exact) ** spark_l
        tol_spark = max(3.0 * math.sqrt(theo_spark_or * (1.0 - theo_spark_or) / n_trials), 0.006)
        learnkit.assert_close(
            emp_spark_or,
            theo_spark_or,
            atol=tol_spark,
            rtol=0.0,
            name=f"Spark OR-only (L={spark_l}, r=1) at J={j_exact:.3f}",
        )

    # Highlight noise suppression at J=0.30: (b=20, r=5) -> 4.7% vs Spark OR-only L=5 -> 83.2%
    noise_banded = 1.0 - (1.0 - 0.30**rows) ** bands
    noise_spark_or = 1.0 - (1.0 - 0.30) ** spark_l
    print(
        f"At J=0.30 noise: textbook (b=20, r=5) candidate rate = {noise_banded:.1%} "
        f"vs Spark OR-only (L=5) = {noise_spark_or:.1%} (pruned by exact Jaccard distance in approxSimilarityJoin)"
    )

    # Save headless verification chart
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.6, 3.6))
    x_pos = np.arange(len(bucket_sizes))
    ax1.bar(x_pos - 0.18, unsigned_biases, width=0.35, color=learnkit.plots.PALETTE[3], label="Unsigned |bias|")
    ax1.bar(x_pos + 0.18, signed_stds, width=0.35, color=learnkit.plots.PALETTE[0], label="Signed std (bias ≈ 0)")
    ax1.set_xticks(x_pos, [str(m) for m in bucket_sizes])
    ax1.set_xlabel("numFeatures ($m$ buckets)")
    ax1.set_ylabel("Inner-product error magnitude")
    ax1.set_title("Challenge 1: Signed vs. Unsigned Hashing")
    ax1.legend(fontsize=8.5)

    j_grid = np.linspace(0.0, 1.0, 250)
    ax2.plot(j_grid, 1.0 - (1.0 - j_grid) ** spark_l, "--", color=learnkit.plots.PALETTE[0], lw=2, label="Spark OR-only (L=5, r=1)")
    ax2.plot(j_grid, 1.0 - (1.0 - j_grid**rows) ** bands, color=learnkit.plots.PALETTE[2], lw=2, label="Textbook (b=20, r=5) — not Spark")
    ax2.axvline((1.0 / bands) ** (1.0 / rows), color="#555555", ls=":", label=r"S-curve inflection $(1/b)^{1/r}$")
    ax2.set_xlabel("True Jaccard similarity $J$")
    ax2.set_ylabel("Candidate probability")
    ax2.set_title("Challenge 2: S-Curve vs. Spark OR-Only")
    ax2.legend(fontsize=8.2)

    out_path = learnkit.artifact_path("00", "08_hashing_and_lsh_challenges.png")
    fig.savefig(out_path, dpi=100)
    plt.close(fig)
    print(f"✅ Challenge 2 solved: Summary chart saved to {out_path}")


if __name__ == "__main__":
    learnkit.setup()
    b_sizes, s_stds, u_biases = challenge_1()
    challenge_2(b_sizes, s_stds, u_biases)
    print("🎉 All 08 challenges completed successfully!")
