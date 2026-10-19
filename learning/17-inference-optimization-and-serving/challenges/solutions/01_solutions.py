"""Folder 17 · Notebook 01 — Reference solutions to challenges.

Run from `learning/`: uv run python 17-inference-optimization-and-serving/challenges/solutions/01_solutions.py

- Challenge 1: Compute the exact memory traffic and arithmetic intensity of Grouped-Query Attention (GQA)
  with H_q=32 and H_kv=8 during decode vs standard Multi-Head Attention (MHA).
- Challenge 2: Build an adaptive scheduler that monitors running TPOT and dynamically sheds or queues
  new prefill requests when TPOT exceeds 30 ms.
"""

import learnkit  # noqa: I001 (deliberately first)

import matplotlib
import pandas as pd

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: GQA vs MHA Memory Bandwidth and Arithmetic Intensity during Decode
# ---------------------------------------------------------------------------------------------------------------------
def compare_gqa_vs_mha_kv_traffic(
    batch_size: int = 16,
    context_len: int = 1024,
    d_model: int = 4096,
    num_heads_q: int = 32,
    num_heads_kv_gqa: int = 8,
    bytes_per_elem: int = 2,  # BF16
) -> pd.DataFrame:
    """Computes KV memory movement and arithmetic intensity per decode token."""
    head_dim = d_model // num_heads_q  # 128

    # Multi-Head Attention (MHA): H_kv = H_q = 32
    kv_bytes_mha = 2 * batch_size * num_heads_q * context_len * head_dim * bytes_per_elem
    # Grouped-Query Attention (GQA): H_kv = 8
    kv_bytes_gqa = 2 * batch_size * num_heads_kv_gqa * context_len * head_dim * bytes_per_elem

    # Attention QK^T + Softmax(A)V FLOPs per decode step: 4 * B * H_q * S * D
    attn_flops = 4.0 * batch_size * num_heads_q * context_len * head_dim

    ai_mha = attn_flops / max(kv_bytes_mha, 1)
    ai_gqa = attn_flops / max(kv_bytes_gqa, 1)

    df = pd.DataFrame([
        {
            "Architecture": "MHA (H_kv=32)",
            "KV Cache Traffic (MB)": kv_bytes_mha / (1024 * 1024),
            "Attention FLOPs (MFLOP)": attn_flops / 1e6,
            "Arithmetic Intensity (FLOPs/B)": ai_mha,
        },
        {
            "Architecture": "GQA (H_kv=8)",
            "KV Cache Traffic (MB)": kv_bytes_gqa / (1024 * 1024),
            "Attention FLOPs (MFLOP)": attn_flops / 1e6,
            "Arithmetic Intensity (FLOPs/B)": ai_gqa,
        },
    ])
    return df


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Adaptive Prefill Admission Scheduler
# ---------------------------------------------------------------------------------------------------------------------
class AdaptivePrefillScheduler:
    """Monitors running TPOT and sheds or delays prefill requests when TPOT exceeds SLO threshold."""

    def __init__(self, target_tpot_slo_ms: float = 30.0, alpha_smooth: float = 0.2) -> None:
        self.target_tpot_slo_ms = target_tpot_slo_ms
        self.alpha_smooth = alpha_smooth
        self.smoothed_tpot_ms = 20.0
        self.admitted_prefills = 0
        self.delayed_prefills = 0

    def update_tpot(self, measured_tpot_ms: float) -> None:
        self.smoothed_tpot_ms = (
            (1.0 - self.alpha_smooth) * self.smoothed_tpot_ms + self.alpha_smooth * measured_tpot_ms
        )

    def can_admit_prefill(self, prompt_tokens: int) -> bool:
        # If smoothed TPOT is already dangerously close to or exceeding SLO, reject/delay prefill
        if self.smoothed_tpot_ms > self.target_tpot_slo_ms:
            self.delayed_prefills += 1
            return False
        # Small prompts (<128 tokens) are safe if TPOT <= SLO
        self.admitted_prefills += 1
        return True


def main() -> None:
    print("=== Challenge 1: GQA vs MHA Memory Bandwidth Analysis ===")
    df = compare_gqa_vs_mha_kv_traffic()
    print(df.to_string(index=False))

    mha_bytes = df.loc[df["Architecture"].str.startswith("MHA"), "KV Cache Traffic (MB)"].item()
    gqa_bytes = df.loc[df["Architecture"].str.startswith("GQA"), "KV Cache Traffic (MB)"].item()
    savings = mha_bytes / gqa_bytes
    print(f"\nKV memory bandwidth savings with GQA: {savings:.1f}x reduction!")
    assert abs(savings - 4.0) < 1e-3, f"Expected 4x reduction, got {savings}"

    print("\n=== Challenge 2: Adaptive Prefill Admission Scheduler ===")
    scheduler = AdaptivePrefillScheduler(target_tpot_slo_ms=30.0)

    # Normal load: TPOT around 22 ms
    for _ in range(10):
        scheduler.update_tpot(22.0)
        assert scheduler.can_admit_prefill(prompt_tokens=64)

    # Spike load: TPOT surges to 35 ms
    for _ in range(5):
        scheduler.update_tpot(35.0)

    # Should shed or delay prefill
    admitted = scheduler.can_admit_prefill(prompt_tokens=256)
    print(f"TPOT under load: {scheduler.smoothed_tpot_ms:.1f} ms | Prefill Admitted: {admitted}")
    assert not admitted, "Scheduler should have throttled prefill when TPOT exceeded 30 ms!"
    print(f"Delayed prefills during spike: {scheduler.delayed_prefills}")
    print("✅ Challenge solutions verified successfully!")


if __name__ == "__main__":
    main()
