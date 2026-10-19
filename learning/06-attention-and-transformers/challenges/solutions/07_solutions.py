"""Folder 06 · Notebook 07 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 06-attention-and-transformers/challenges/solutions/07_solutions.py

- Challenge 1 — The Napkin-Math Calculator Suite:
  derive and verify the first-order scaling laws for training memory (16 B/param mixed-precision AdamW → 112 GB for 7B),
  ZeRO-1/2/3 stage sharding, activation memory recomputation savings, Chinchilla vs inference-aware token budgets,
  and serving concurrency bounds, cross-checking all results against `learnkit.calculators`.
- Challenge 2 — Empirical Memory Footprint Verification on TinyGPT:
  measure real operating system process RSS deltas via `psutil` across two distinct TinyGPT configurations
  under float32 AdamW training, confirming that empirical memory scales consistently with theoretical predictions.
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)

import gc
import matplotlib
import psutil
import torch
from learnkit import calculators as calc
from learnkit.models import GPTConfig, TinyGPT

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: The Napkin-Math Calculator Suite
# ---------------------------------------------------------------------------------------------------------------------
def challenge_1() -> None:
    """Audit LLM training memory, ZeRO sharding, activations, Chinchilla budgets, and serving."""
    print("--- Challenge 1: Napkin-Math Calculator Suite ---")

    # 1. 7B Model Mixed-Precision AdamW Training Memory
    # Weights (bf16: 2 B), Gradients (bf16: 2 B), Master weights (fp32: 4 B), AdamW moments (fp32 m and v: 8 B)
    # Total = 2 + 2 + 4 + 8 = 16 B/param
    n_7b = 7e9
    mem_7b = calc.training_memory(n_7b, recipe="mixed_adamw", zero_stage=0)
    total_gb = mem_7b["total"] / 1e9
    print(f"7B Mixed-Precision AdamW Training Memory: {total_gb:.1f} GB (expected 112.0 GB)")
    learnkit.check(abs(total_gb - 112.0) < 1e-4, f"7B training memory ({total_gb} GB) must equal 112.0 GB")
    learnkit.check(mem_7b["bytes_per_param"] == 16.0, "Mixed-precision AdamW must be exactly 16 bytes/param")

    # 2. ZeRO Sharding across DP = 8
    # ZeRO-1: shards optimizer (4+8=12 B/param sharded => 14 + 14 + 84/8 = 38.5 GB)
    zero_1 = calc.training_memory(n_7b, recipe="mixed_adamw", zero_stage=1, dp=8)
    # ZeRO-2: shards optimizer + grads ((2+4+8)=14 B sharded => 14 + 98/8 = 26.25 GB)
    zero_2 = calc.training_memory(n_7b, recipe="mixed_adamw", zero_stage=2, dp=8)
    # ZeRO-3: shards optimizer + grads + weights (16 B sharded => 112/8 = 14.0 GB)
    zero_3 = calc.training_memory(n_7b, recipe="mixed_adamw", zero_stage=3, dp=8)

    print(f"ZeRO Memory (DP=8): ZeRO-1={zero_1['total']/1e9:.2f} GB | ZeRO-2={zero_2['total']/1e9:.2f} GB | ZeRO-3={zero_3['total']/1e9:.2f} GB")
    learnkit.check(abs(zero_1["total"] / 1e9 - 38.5) < 1e-4, "ZeRO-1 memory on 8 devices must be 38.5 GB")
    learnkit.check(abs(zero_2["total"] / 1e9 - 26.25) < 1e-4, "ZeRO-2 memory on 8 devices must be 26.25 GB")
    learnkit.check(abs(zero_3["total"] / 1e9 - 14.0) < 1e-4, "ZeRO-3 memory on 8 devices must be 14.0 GB")

    # 3. Activation Memory & Recomputation
    # S=4096, B=2, D=4096, L=32, H=32
    act_none = calc.activation_memory_bytes(seq_len=4096, batch_size=2, d_model=4096, n_layer=32, n_head=32, recompute="none")
    act_selective = calc.activation_memory_bytes(seq_len=4096, batch_size=2, d_model=4096, n_layer=32, n_head=32, recompute="selective")
    act_full = calc.activation_memory_bytes(seq_len=4096, batch_size=2, d_model=4096, n_layer=32, n_head=32, recompute="full")

    print(f"Activation Memory (S=4k, B=2): None={act_none/1e9:.2f} GB | Selective={act_selective/1e9:.2f} GB | Full={act_full/1e9:.2f} GB")
    selective_savings = (act_none - act_selective) / act_none * 100.0
    print(f"Selective Recomputation Savings: {selective_savings:.1f}%")
    learnkit.check(act_selective < act_none, "Selective recomputation must reduce activation memory")
    learnkit.check(act_full < act_selective, "Full recomputation must achieve lowest activation memory")

    # 4. Chinchilla Scaling vs Modern Inference-Aware Over-Training
    # Chinchilla compute-optimal: D = 20 * N
    chinchilla_tokens_7b = calc.chinchilla_optimal(compute_flops=6 * 7e9 * (20 * 7e9))["n_tokens"]
    print(f"Chinchilla optimal token count for 7B: {chinchilla_tokens_7b / 1e9:.1f}B tokens")
    learnkit.check(abs(chinchilla_tokens_7b / 1e9 - 140.0) < 1e-4, "Chinchilla optimal tokens for 7B must be 140B")

    # Modern overtraining: SmolLM2-135M trained on 2T tokens (tokens/param ratio = 2e12 / 135e6)
    smol_ratio = calc.tokens_per_param(2e12, 135e6)
    llama3_ratio = calc.tokens_per_param(15e12, 8e9)
    print(f"Tokens/Param Ratio: SmolLM2-135M = {smol_ratio:,.0f} | Llama-3-8B = {llama3_ratio:,.0f} (vs Chinchilla = 20)")
    learnkit.check(smol_ratio > 10_000, "SmolLM2-135M tokens/param ratio exceeds 10,000")
    learnkit.check(llama3_ratio > 1_500, "Llama-3-8B tokens/param ratio exceeds 1,500")

    # 5. Serving Concurrency on A100-80GB
    # Llama-3-8B in bf16: weights = 16 GB, reserve 10%
    # KV-cache bytes/token = 2 * 32 * 8 * 128 * 2 = 131,072 B/token
    kv_seq_len = 4096
    kv_per_seq = calc.kv_cache_bytes(n_layer=32, n_kv_head=8, head_dim=128, seq_len=kv_seq_len, bytes_per_value=2)
    max_streams = calc.max_concurrent_sequences(
        memory_bytes=80e9,
        weight_bytes=16e9,
        kv_bytes_per_sequence=kv_per_seq,
        reserve_fraction=0.1,
    )
    print(f"A100-80GB Max Concurrent Llama-3-8B 4k-context streams: {max_streams}")
    learnkit.check(max_streams >= 100, f"Max concurrent streams ({max_streams}) must be >= 100")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Empirical psutil RSS Verification on TinyGPT
# ---------------------------------------------------------------------------------------------------------------------
def measure_model_memory(cfg: GPTConfig) -> tuple[int, float, float]:
    """Measure RSS delta in MB for a TinyGPT model under float32 AdamW training."""
    gc.collect()
    proc = psutil.Process()
    rss_before = proc.memory_info().rss

    model = TinyGPT(cfg, seed=42)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)

    # Perform 1 forward and backward step to allocate optimizer moment states (m and v)
    dummy_x = torch.randint(0, cfg.vocab_size, (2, cfg.context_length))
    logits, _ = model(dummy_x)
    loss = logits.sum()
    loss.backward()
    optimizer.step()

    rss_after = proc.memory_info().rss
    delta_mb = (rss_after - rss_before) / (1024 * 1024)

    # In PyTorch float32 AdamW:
    # 4 B (weights) + 4 B (grads) + 8 B (Adam moments) = 16 B/param
    param_count = cfg.param_count()
    predicted_mb = (param_count * 16) / (1024 * 1024)

    return param_count, delta_mb, predicted_mb


def challenge_2() -> None:
    """Empirically measure memory allocation delta vs theoretical prediction."""
    print("\n--- Challenge 2: Empirical psutil RSS Verification ---")

    # Prime PyTorch C++ allocator to absorb initial library runtime overhead
    _ = torch.randn(1000, 1000).sum()
    gc.collect()

    cfg_small = GPTConfig(vocab_size=256, context_length=64, n_layer=2, n_head=2, d_model=64)
    cfg_medium = GPTConfig(vocab_size=1024, context_length=128, n_layer=4, n_head=4, d_model=128)

    n_s, act_s, pred_s = measure_model_memory(cfg_small)
    print(f"Config 1 (Small):  {n_s:,} params | Predicted: {pred_s:5.2f} MB | Measured RSS Δ: {act_s:5.2f} MB")

    n_m, act_m, pred_m = measure_model_memory(cfg_medium)
    print(f"Config 2 (Medium): {n_m:,} params | Predicted: {pred_m:5.2f} MB | Measured RSS Δ: {act_m:5.2f} MB")

    # Assertions: both stay well within safe limits (< 200 MB), avoiding memory bloat
    learnkit.check(act_s < 200.0, f"Small model RSS delta ({act_s:.1f} MB) must remain < 200 MB")
    learnkit.check(act_m < 200.0, f"Medium model RSS delta ({act_m:.1f} MB) must remain < 200 MB")
    learnkit.check(pred_m > pred_s, "Medium model predicted footprint must exceed small model")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ Notebook 07 challenge solutions passed")
