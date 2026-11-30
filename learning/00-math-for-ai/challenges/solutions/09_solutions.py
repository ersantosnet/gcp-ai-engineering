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
"""Solutions to the challenges of 09_distributed_aggregation_and_parallelism.ipynb.

Run from learning/: uv run --offline python 00-math-for-ai/challenges/solutions/09_solutions.py
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import learnkit  # noqa: I001
import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04 & Q13)

import matplotlib.pyplot as plt  # noqa: E402, I001
import numpy as np  # noqa: E402, I001
import pandas as pd  # noqa: E402, I001


# --------------------------------------------------------------------------------------------
# Challenge 1 — Weighted Parallel Covariance (`weightCol` Chan Merge)
# --------------------------------------------------------------------------------------------
@dataclass
class WeightedCoMoment:
    """Associative, shift-invariant weighted mean & cross-covariance summary (Spark weightCol)."""

    weight_sum: float
    mean_x: np.ndarray
    mean_y: np.ndarray
    co_xy: np.ndarray

    @classmethod
    def from_partition(
        cls,
        x_part: np.ndarray,
        y_part: np.ndarray,
        w_part: np.ndarray,
        *,
        dx: int,
        dy: int,
    ) -> WeightedCoMoment:
        x_arr = np.asarray(x_part, dtype=np.float64)
        y_arr = np.asarray(y_part, dtype=np.float64)
        w_arr = np.asarray(w_part, dtype=np.float64).ravel()
        if w_arr.size == 0 or float(w_arr.sum()) <= 0.0:
            return cls(0.0, np.zeros(dx), np.zeros(dy), np.zeros((dx, dy)))
        w_sum = float(w_arr.sum())
        mu_x = (w_arr[:, None] * x_arr).sum(axis=0) / w_sum
        mu_y = (w_arr[:, None] * y_arr).sum(axis=0) / w_sum
        dx_mat = x_arr - mu_x
        dy_mat = y_arr - mu_y
        co_xy = (dx_mat * w_arr[:, None]).T @ dy_mat
        return cls(w_sum, mu_x, mu_y, co_xy)

    def merge(self, other: WeightedCoMoment) -> WeightedCoMoment:
        if self.weight_sum == 0.0:
            return WeightedCoMoment(other.weight_sum, other.mean_x.copy(), other.mean_y.copy(), other.co_xy.copy())
        if other.weight_sum == 0.0:
            return WeightedCoMoment(self.weight_sum, self.mean_x.copy(), self.mean_y.copy(), self.co_xy.copy())
        w_ab = self.weight_sum + other.weight_sum
        delta_x = other.mean_x - self.mean_x
        delta_y = other.mean_y - self.mean_y
        mu_x_ab = self.mean_x + (other.weight_sum / w_ab) * delta_x
        mu_y_ab = self.mean_y + (other.weight_sum / w_ab) * delta_y
        co_ab = self.co_xy + other.co_xy + (self.weight_sum * other.weight_sum / w_ab) * np.outer(delta_x, delta_y)
        return WeightedCoMoment(w_ab, mu_x_ab, mu_y_ab, co_ab)

    @property
    def cov_pop(self) -> np.ndarray:
        return self.co_xy / self.weight_sum


def challenge_1() -> WeightedCoMoment:
    """Verify weighted parallel cross-covariance merge against np.cov(..., aweights=w, ddof=0)."""
    print("--- Running Challenge 1: Weighted Parallel Covariance (weightCol Chan Merge) ---")
    local_rng = np.random.default_rng(42)
    n_rows = 30_000 if learnkit.FAST_MODE else 120_000
    dx, dy = 4, 3

    # Shifted correlated features + positive importance weights
    z = local_rng.normal(size=(n_rows, 3))
    x_all = z @ np.array([[2.0, -1.0, 0.4, 1.2], [0.5, 1.8, -0.7, 0.0], [-0.3, 0.2, 2.5, -1.5]]) + np.array(
        [5_000.0, -250.0, 10.0, 800.0]
    )
    y_all = z @ np.array([[1.4, -0.6, 0.9], [-0.8, 2.1, 0.3], [0.5, 0.4, -1.7]]) + np.array([-1_200.0, 40.0, 300.0])
    weights = local_rng.exponential(scale=2.5, size=n_rows) + 0.05

    # 9 uneven partitions (including an empty 0-row shard and a 1-row shard)
    cuts = [0, 0, 1, int(0.03 * n_rows), int(0.11 * n_rows), int(0.29 * n_rows), int(0.64 * n_rows), int(0.88 * n_rows), n_rows]
    level = [
        WeightedCoMoment.from_partition(
            x_all[cuts[i] : cuts[i + 1]],
            y_all[cuts[i] : cuts[i + 1]],
            weights[cuts[i] : cuts[i + 1]],
            dx=dx,
            dy=dy,
        )
        for i in range(len(cuts) - 1)
    ]
    while len(level) > 1:
        nxt = [level[i].merge(level[i + 1]) for i in range(0, len(level) - 1, 2)]
        if len(level) % 2 == 1:
            nxt.append(level[-1])
        level = nxt
    root = level[0]

    # Reference full-dataset weighted covariance via np.cov on stacked [X, Y]
    xy_full = np.hstack([x_all, y_all])
    ref_cov_full = np.cov(xy_full, rowvar=False, aweights=weights, ddof=0)
    ref_cov_xy = ref_cov_full[:dx, dx:]
    ref_mean_x = np.average(x_all, axis=0, weights=weights)
    ref_mean_y = np.average(y_all, axis=0, weights=weights)

    learnkit.assert_close(root.mean_x, ref_mean_x, rtol=1e-12, name="Weighted Chan mean_x vs np.average")
    learnkit.assert_close(root.mean_y, ref_mean_y, rtol=1e-12, name="Weighted Chan mean_y vs np.average")
    learnkit.assert_close(root.cov_pop, ref_cov_xy, rtol=1e-12, atol=1e-13, name="Weighted Chan cov_xy vs np.cov(aweights)")
    print("✅ Challenge 1 solved: Shift-invariant weighted parallel covariance verified")
    return root


# --------------------------------------------------------------------------------------------
# Challenge 2 — Selective Heavy-Hitter Salting & AQE Skew-Split Planner
# --------------------------------------------------------------------------------------------
def selective_salted_join(
    fact_df: pd.DataFrame,
    dim_df: pd.DataFrame,
    *,
    hot_keys: set[int],
    salt_buckets: int,
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Salt ONLY heavy-hitter keys across `salt_buckets` while keeping long-tail keys at salt=0."""
    if salt_buckets < 2:
        raise ValueError("salt_buckets must be >= 2")

    fact_out = fact_df.copy()
    is_hot_fact = fact_out["key"].isin(hot_keys).to_numpy()
    row_seq = np.arange(len(fact_out), dtype=np.int64)
    fact_out["salt"] = np.where(is_hot_fact, row_seq % salt_buckets, 0)

    # Right-side dimension table: explode ONLY hot keys across 0..S-1; keep cold keys at salt=0
    dim_hot = dim_df[dim_df["key"].isin(hot_keys)].copy()
    dim_cold = dim_df[~dim_df["key"].isin(hot_keys)].copy()
    dim_cold["salt"] = 0

    if not dim_hot.empty:
        salt_frame = pd.DataFrame({"salt": np.arange(salt_buckets, dtype=np.int64)})
        dim_hot_salted = dim_hot.merge(salt_frame, how="cross")
        dim_salted = pd.concat([dim_cold, dim_hot_salted], ignore_index=True)
    else:
        dim_salted = dim_cold

    # Measure 200-partition task skew before vs. after selective salting
    n_parts = 200
    unsalted_pids = ((fact_out["key"].to_numpy(dtype=np.int64) * 2_654_435_761) & 0x7FFFFFFF) % n_parts
    salted_pids = (
        (fact_out["key"].to_numpy(dtype=np.int64) * 2_654_435_761 + fact_out["salt"].to_numpy(dtype=np.int64) * 40_503)
        & 0x7FFFFFFF
    ) % n_parts
    u_counts = np.bincount(unsalted_pids, minlength=n_parts)
    s_counts = np.bincount(salted_pids, minlength=n_parts)

    joined = fact_out.merge(dim_salted, on=["key", "salt"], how="inner")
    metrics = {
        "unsalted_skew_x": float(u_counts.max()) / max(1.0, float(np.median(u_counts))),
        "selective_skew_x": float(s_counts.max()) / max(1.0, float(np.median(s_counts))),
        "full_salt_dim_rows": float(len(dim_df) * salt_buckets),
        "selective_dim_rows": float(len(dim_salted)),
        "dim_bloat_reduction_pct": (1.0 - len(dim_salted) / (len(dim_df) * salt_buckets)) * 100.0,
    }
    return joined, metrics


def plan_aqe_skew_and_coalesce(
    part_sizes_mb: list[float],
    *,
    advisory_mb: float = 64.0,
    skew_factor: float = 5.0,
    skew_threshold_mb: float = 256.0,
    parallelism_first: bool = True,
    cluster_cores: int = 16,
) -> list[float]:
    """Simulate post-AQE partition sizes (coalescing small partitions + splitting skewed join partitions)."""
    sizes = np.asarray(part_sizes_mb, dtype=np.float64)
    median_mb = float(np.median(sizes))
    skew_floor = max(skew_threshold_mb, skew_factor * median_mb)
    is_skewed = sizes > skew_floor
    non_skewed = sizes[~is_skewed]
    mean_non_skew = float(non_skewed.mean()) if non_skewed.size else advisory_mb
    split_target = max(advisory_mb, mean_non_skew)

    coalesce_cap = min(advisory_mb, max(1.0, float(non_skewed.sum()) / cluster_cores)) if parallelism_first else advisory_mb

    final_parts: list[float] = []
    acc = 0.0
    for sz, sk in zip(sizes, is_skewed, strict=True):
        if sk:
            if acc > 0.0:
                final_parts.append(acc)
                acc = 0.0
            n_sub = int(math.ceil(sz / split_target))
            final_parts.extend([float(sz / n_sub)] * n_sub)
        else:
            if acc > 0.0 and acc + sz > coalesce_cap:
                final_parts.append(acc)
                acc = float(sz)
            else:
                acc += float(sz)
    if acc > 0.0:
        final_parts.append(acc)
    return final_parts


def challenge_2() -> dict[str, float]:
    """Verify selective heavy-hitter salting (>93% right-table savings) and Spark AQE skew planning."""
    print("\n--- Running Challenge 2: Selective Heavy-Hitter Salting & AQE Skew-Split Planner ---")
    local_rng = np.random.default_rng(7)
    n_fact = 50_000 if learnkit.FAST_MODE else 200_000
    n_dim_keys = 1_000
    salt_buckets = 16

    # 2 heavy-hitter keys hold 30% and 12% of all rows; 998 cold keys share the remaining 58%
    n_k0 = int(0.30 * n_fact)
    n_k1 = int(0.12 * n_fact)
    n_tail = n_fact - n_k0 - n_k1
    fact_keys = np.concatenate(
        [
            np.zeros(n_k0, dtype=np.int64),
            np.ones(n_k1, dtype=np.int64),
            local_rng.integers(2, n_dim_keys, size=n_tail, dtype=np.int64),
        ]
    )
    local_rng.shuffle(fact_keys)
    fact_df = pd.DataFrame({"row_id": np.arange(n_fact), "key": fact_keys, "amount": local_rng.exponential(20.0, size=n_fact)})
    dim_df = pd.DataFrame({"key": np.arange(n_dim_keys, dtype=np.int64), "rate": local_rng.uniform(0.5, 2.0, size=n_dim_keys)})

    # Identify heavy hitters exceeding 2% share (> 20x uniform share)
    freq = fact_df["key"].value_counts(normalize=True)
    detected_hot = {int(k) for k, share in freq.items() if share > 0.02}
    learnkit.assert_equal(sorted(detected_hot), [0, 1], name="Detected heavy-hitter keys")

    joined_sel, metrics = selective_salted_join(fact_df, dim_df, hot_keys=detected_hot, salt_buckets=salt_buckets)
    joined_ref = fact_df.merge(dim_df, on="key", how="inner")

    rev_sel = (joined_sel["amount"] * joined_sel["rate"]).sum()
    rev_ref = (joined_ref["amount"] * joined_ref["rate"]).sum()
    learnkit.assert_equal(len(joined_sel), len(joined_ref), name="Selective salted join row count parity")
    learnkit.assert_close(rev_sel, rev_ref, rtol=1e-12, name="Selective salted join weighted revenue parity")
    learnkit.check(
        metrics["dim_bloat_reduction_pct"] > 93.0,
        f"Selective salting saved {metrics['dim_bloat_reduction_pct']:.1f}% right-table rows "
        f"({int(metrics['selective_dim_rows'])} vs {int(metrics['full_salt_dim_rows'])})",
    )
    learnkit.check(
        metrics["selective_skew_x"] < metrics["unsalted_skew_x"] / 8.0,
        f"Max/median task skew dropped from {metrics['unsalted_skew_x']:.1f}x to {metrics['selective_skew_x']:.2f}x",
    )

    # Verify AQE skew-splitting + parallelismFirst coalescing behavior
    raw_stage_mb = [10.0, 14.0, 15.0, 18.0, 450.0]
    post_pf_true = plan_aqe_skew_and_coalesce(raw_stage_mb, skew_threshold_mb=256.0, parallelism_first=True, cluster_cores=16)
    post_pf_false = plan_aqe_skew_and_coalesce(raw_stage_mb, skew_threshold_mb=256.0, parallelism_first=False, cluster_cores=16)
    learnkit.assert_close(sum(post_pf_true), sum(raw_stage_mb), rtol=1e-12, name="AQE preserves total stage MB")
    learnkit.check(
        len(post_pf_false) < len(post_pf_true),
        f"parallelismFirst=False coalesces non-skewed partitions tighter ({len(post_pf_false)} vs {len(post_pf_true)} post-AQE tasks)",
    )
    learnkit.check(max(post_pf_false) <= 64.0, f"Every post-AQE partition <= 64 MB advisory target (max={max(post_pf_false):.2f} MB)")

    # Render and close a headless verification figure (validates Q13 Agg pipeline)
    fig, ax = plt.subplots(figsize=(6.0, 3.2))
    ax.bar(["Unsalted", "Selective 16-Salt"], [metrics["unsalted_skew_x"], metrics["selective_skew_x"]])
    ax.set_ylabel("Max / median partition load")
    ax.set_title("Selective Heavy-Hitter Salting Skew Reduction")
    plt.close(fig)

    print("✅ Challenge 2 solved: Selective heavy-hitter salting & AQE skew planner verified")
    return metrics


if __name__ == "__main__":
    learnkit.setup(42, style=False)
    challenge_1()
    challenge_2()
    print("\n🎉 All Notebook 09 challenges verified successfully!")
