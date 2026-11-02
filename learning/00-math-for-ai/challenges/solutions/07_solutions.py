"""Solutions to the challenges of 07_vectorized_vs_row_based_processing.ipynb.

Run from learning/: uv run --offline python 00-math-for-ai/challenges/solutions/07_solutions.py
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import learnkit  # noqa: I001
import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04 & Q13)

import matplotlib.pyplot as plt  # noqa: E402, I001
import numpy as np  # noqa: E402, I001
import pandas as pd  # noqa: E402, I001

try:
    import pyarrow as pa  # noqa: E402

    HAS_ARROW = True
except ImportError:  # pragma: no cover - optional eda group fallback
    pa = None  # type: ignore[assignment]
    HAS_ARROW = False


# --------------------------------------------------------------------------------------------
# Challenge 1 — Vectorized Multi-Tier Token Billing & Scatter-Add GROUP BY (`np.bincount`)
# --------------------------------------------------------------------------------------------
def row_loop_tenant_billing(
    tenant_ids: np.ndarray,
    tokens_in: np.ndarray,
    tokens_out: np.ndarray,
    n_tenants: int,
) -> np.ndarray:
    """Reference row-by-row loop using scalar `if/elif/else` and Python dict accumulation."""
    totals: dict[int, float] = {t: 0.0 for t in range(n_tenants)}
    for i in range(tenant_ids.shape[0]):
        tin = float(tokens_in[i])
        tout = float(tokens_out[i])
        total_tok = tin + tout
        if total_tok >= 8_000.0:
            discount = 0.70  # Enterprise volume discount (30% off)
        elif total_tok >= 2_000.0:
            discount = 0.85  # Growth tier discount (15% off)
        else:
            discount = 1.00  # Standard rate
        cost = ((tin * 0.15 + tout * 0.60) / 1_000_000.0) * discount
        totals[int(tenant_ids[i])] += cost
    return np.array([totals[t] for t in range(n_tenants)], dtype=np.float64)


def vectorized_tenant_billing(
    tenant_ids: np.ndarray,
    tokens_in: np.ndarray,
    tokens_out: np.ndarray,
    n_tenants: int,
) -> np.ndarray:
    """Loop-free vectorized multi-tier pricing (`np.select`) + scatter-add (`np.bincount`)."""
    tin = np.asarray(tokens_in, dtype=np.float64)
    tout = np.asarray(tokens_out, dtype=np.float64)
    total_tok = tin + tout

    discount = np.select(
        [total_tok >= 8_000.0, total_tok >= 2_000.0],
        [0.70, 0.85],
        default=1.00,
    )
    per_request_cost = ((tin * 0.15 + tout * 0.60) / 1_000_000.0) * discount
    return np.bincount(tenant_ids, weights=per_request_cost, minlength=n_tenants)


def challenge_1() -> tuple[float, float]:
    """Verify vectorized piecewise billing + scatter-add GROUP BY against row loop and pandas."""
    print("--- Running Challenge 1: Vectorized Multi-Tier Billing & Scatter-Add GROUP BY ---")
    local_rng = np.random.default_rng(42)
    n_requests = 50_000 if learnkit.FAST_MODE else 200_000
    n_tenants = 500

    tenant_ids = local_rng.integers(0, n_tenants, size=n_requests, dtype=np.int64)
    tokens_in = local_rng.integers(100, 9_000, size=n_requests, dtype=np.int64)
    tokens_out = local_rng.integers(50, 2_500, size=n_requests, dtype=np.int64)

    t0 = time.perf_counter()
    row_bills = row_loop_tenant_billing(tenant_ids, tokens_in, tokens_out, n_tenants)
    ms_row = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    vec_bills = vectorized_tenant_billing(tenant_ids, tokens_in, tokens_out, n_tenants)
    ms_vec = (time.perf_counter() - t0) * 1000.0

    # Cross-verify against pandas groupby
    tin_f = tokens_in.astype(np.float64)
    tout_f = tokens_out.astype(np.float64)
    tot = tin_f + tout_f
    disc = np.where(tot >= 8_000.0, 0.70, np.where(tot >= 2_000.0, 0.85, 1.00))
    df_ref = pd.DataFrame({
        "tenant_id": tenant_ids,
        "cost": ((tin_f * 0.15 + tout_f * 0.60) / 1_000_000.0) * disc,
    })
    pd_bills = (
        df_ref.groupby("tenant_id")["cost"]
        .sum()
        .reindex(range(n_tenants), fill_value=0.0)
        .to_numpy()
    )

    learnkit.assert_close(vec_bills, row_bills, rtol=1e-12, name="Vectorized bincount vs Row dict loop")
    learnkit.assert_close(vec_bills, pd_bills, rtol=1e-12, name="Vectorized bincount vs pandas groupby")
    print(f"Row dict loop: {ms_row:7.2f} ms | Vectorized np.select + np.bincount: {ms_vec:5.2f} ms ({ms_row / ms_vec:,.1f}x faster)")
    print("✅ Challenge 1 solved: Loop-free multi-tier scatter-add GROUP BY verified")
    return ms_row, ms_vec


# --------------------------------------------------------------------------------------------
# Challenge 2 — Zero-Decompression RLEColumn Kernel & Arrow Zero-Copy Validity Verifier
# --------------------------------------------------------------------------------------------
@dataclass
class RLEColumn:
    """Run-length encoded column storing `(run_values, run_lengths)` without O(N) expansion."""

    run_values: np.ndarray
    run_lengths: np.ndarray

    @classmethod
    def encode(cls, values: np.ndarray) -> RLEColumn:
        arr = np.asarray(values)
        if arr.size == 0:
            return cls(arr.copy(), np.zeros(0, dtype=np.int64))
        changes = np.flatnonzero(arr[1:] != arr[:-1]) + 1
        starts = np.concatenate(([0], changes))
        stops = np.concatenate((changes, [arr.size]))
        return cls(run_values=arr[starts], run_lengths=(stops - starts).astype(np.int64))

    def weighted_sum_above(self, min_val: float, scale: float) -> float:
        """Evaluate SUM(val * scale) WHERE val >= min_val in O(R) runs without decompression!"""
        mask = self.run_values >= min_val
        return float(np.sum(self.run_values[mask] * scale * self.run_lengths[mask]))


def pack_arrow_validity_lsb(is_valid: np.ndarray) -> bytes:
    """Pack boolean validity flags into Apache Arrow's LSB-first 1-bit validity bitmap."""
    valid_u8 = np.asarray(is_valid, dtype=np.uint8)
    n_bytes = (valid_u8.size + 7) // 8
    padded = np.zeros(n_bytes * 8, dtype=np.uint8)
    padded[: valid_u8.size] = valid_u8
    weights = (1 << np.arange(8, dtype=np.uint8))
    return (padded.reshape(n_bytes, 8) * weights).sum(axis=1, dtype=np.uint8).tobytes()


def challenge_2(ms_row_ch1: float, ms_vec_ch1: float) -> None:
    """Verify O(R) compressed RLE aggregation and Apache Arrow zero-copy + bitmap invariants."""
    print("--- Running Challenge 2: Zero-Decompression RLE Kernel & Arrow Buffer Verifier ---")
    n_total = 200_000 if learnkit.FAST_MODE else 1_000_000
    base_pattern = np.array([1.0, 3.0, 15.0, 1.0, 3.0, 15.0, 3.0, 1.0], dtype=np.float64)
    clustered_col = np.repeat(base_pattern, n_total // base_pattern.size)

    rle = RLEColumn.encode(clustered_col)
    t0 = time.perf_counter()
    res_decompressed = float(np.sum(clustered_col[clustered_col >= 3.0] * 0.25))
    ms_uncompressed = (time.perf_counter() - t0) * 1000.0

    t0 = time.perf_counter()
    res_rle = rle.weighted_sum_above(min_val=3.0, scale=0.25)
    ms_rle = (time.perf_counter() - t0) * 1000.0

    learnkit.assert_close(res_rle, res_decompressed, rtol=1e-12, name="O(R) RLE sum vs O(N) uncompressed sum")
    print(f"Compressed {n_total:,} elements -> R={rle.run_values.size} runs | Uncompressed: {ms_uncompressed:.3f} ms vs RLE: {ms_rle:.4f} ms")

    if HAS_ARROW:
        # 1. Verify zero-copy memory sharing on non-null contiguous Arrow float64 array
        src_np = np.linspace(0.0, 99.0, 128, dtype=np.float64)
        pa_clean = pa.array(src_np)
        zero_copy_view = pa_clean.to_numpy(zero_copy_only=True)
        assert np.shares_memory(src_np, zero_copy_view), "Expected zero-copy buffer sharing with PyArrow!"

        # 2. Verify LSB 1-bit validity bitmap byte parity on nullable Arrow array
        valid_mask = np.array([True, False, True, True, False, True, True, True, True, False, False, True])
        pa_null = pa.array(np.arange(valid_mask.size, dtype=np.float64), mask=~valid_mask)
        expected_bytes = bytes(memoryview(pa_null.buffers()[0]).cast("B"))[: (valid_mask.size + 7) // 8]
        learnkit.assert_equal(pack_arrow_validity_lsb(valid_mask), expected_bytes, name="Arrow LSB validity bitmap")
        print("✅ Verified PyArrow zero-copy buffer sharing (`zero_copy_only=True`) and 1-bit validity bitmap")

    # Save headless verification chart
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    labels = ["Row Dict Loop\n(Challenge 1)", "Vectorized bincount\n(Challenge 1)", "Uncompressed NumPy\n(Challenge 2)", "Compressed RLE O(R)\n(Challenge 2)"]
    latencies = [ms_row_ch1, ms_vec_ch1, ms_uncompressed, max(ms_rle, 1e-4)]
    colors = [learnkit.plots.PALETTE[3], learnkit.plots.PALETTE[2], learnkit.plots.PALETTE[0], learnkit.plots.PALETTE[1]]
    ax.bar(labels, latencies, color=colors, edgecolor="#2d3436", width=0.55)
    ax.set_yscale("log")
    ax.set_ylabel("Execution Time (ms, log scale)")
    ax.set_title("Notebook 07 Challenges: Vectorized & Compressed Execution Speedups")
    ax.grid(True, which="both", axis="y", alpha=0.3)

    out_path = learnkit.artifact_path("00", "07_vectorized_speedup_summary.png")
    fig.savefig(out_path, dpi=100)
    plt.close(fig)
    print(f"✅ Challenge 2 solved: Summary chart saved to {out_path}")


if __name__ == "__main__":
    learnkit.setup()
    t_row, t_vec = challenge_1()
    challenge_2(t_row, t_vec)
    print("🎉 All 07 challenges completed successfully!")
