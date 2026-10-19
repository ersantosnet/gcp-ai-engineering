"""Back-of-the-envelope calculators for LLM training and serving (pure Python, no PyTorch).

AI engineers size jobs before they launch them: *will it fit, how long will it take, what will it cost?*
These helpers implement the standard first-order formulas so notebooks can show the arithmetic and then
check it against a real model (``sum(p.numel() for p in model.parameters())``, measured memory, measured
tokens per second)::

    from learnkit import calculators as calc

    p = calc.transformer_params(vocab_size=49_152, d_model=576, n_layer=30, n_head=9, n_kv_head=3, d_ff=1_536)
    p["total"]                                    # 134_515_008 (SmolLM2-135M)
    calc.human_bytes(calc.training_memory(7e9)["total"])          # '112.0 GB' (mixed-precision AdamW)
    calc.kv_cache_bytes(n_layer=32, n_kv_head=8, head_dim=128, seq_len=1)   # 131_072 B/token (Llama-3-8B)

Formulas and their sources
--------------------------
* Parameter counts: sum of the weight matrices of a decoder block (attention, MLP, norms) — exact for
  GPT-2 and Llama-style models (unit tests pin GPT-2 small, SmolLM2-135M, Qwen2.5-0.5B, Llama-3-8B).
* Training memory: weights + gradients + optimizer states (+ fp32 master weights for mixed precision),
  optionally sharded by ZeRO — *The Ultra-Scale Playbook* (Hugging Face, 2025) and Rajbhandari et al.
  2020 (ZeRO).
* Activation memory: ``s·b·h·(34 + 5·a·s/h)`` bytes per layer with 16-bit activations — Korthikanti et al.
  2022, *Reducing Activation Recomputation in Large Transformer Models*.
* Compute: ``C ≈ 6·N·D`` training FLOPs (Kaplan et al. 2020) and the Chinchilla rule of thumb
  ``D ≈ 20·N`` (Hoffmann et al. 2022).
* Serving: the KV cache holds ``2·L·H_kv·D_head`` values per token; decoding one token reads every weight
  (memory-bound), prefill is compute-bound (≈ ``2·N`` FLOPs per prompt token).

All results are *estimates*: real frameworks add buffers, fragmentation and communication overheads.
Byte formatting uses decimal SI units (1 GB = 10⁹ bytes) unless ``binary=True``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

__all__ = [
    "ACCELERATORS",
    "Accelerator",
    "activation_memory_bytes",
    "bits_per_byte",
    "chinchilla_optimal",
    "decode_seconds_per_token",
    "human_bytes",
    "human_count",
    "kv_cache_bytes",
    "max_concurrent_sequences",
    "perplexity",
    "prefill_seconds",
    "tokens_per_param",
    "training_flops",
    "training_memory",
    "transformer_params",
    "wall_clock_seconds",
]


# --- parameter counts ---------------------------------------------------------------------------------------
def transformer_params(*, vocab_size: int, d_model: int, n_layer: int, n_head: int, n_kv_head: int | None = None,
                       d_ff: int | None = None, gated_mlp: bool = True, norm: Literal["rms", "layer"] = "rms",
                       bias: bool = False, qkv_bias: bool = False, tie_embeddings: bool = True,
                       learned_positions: int = 0) -> dict[str, int]:
    """Parameter breakdown of a decoder-only transformer.

    Defaults describe a Llama-style block (RoPE, RMSNorm, SwiGLU, no biases, tied embeddings). For GPT-2
    use ``gated_mlp=False, norm="layer", bias=True, learned_positions=1024, d_ff=4*d_model``; for Qwen2
    use ``qkv_bias=True``. ``d_ff=None`` means ``4·d_model`` (non-gated) or ``8/3·d_model`` (gated).

    Returns a dict with ``embedding``, ``positions``, ``attention``, ``mlp``, ``norms``, ``head``,
    ``per_layer``, ``non_embedding`` and ``total`` (``non_embedding`` excludes token/position
    embeddings and an untied LM head, as in the scaling-law papers).
    """
    n_kv_head = n_head if n_kv_head is None else n_kv_head
    if d_model % n_head or n_head % n_kv_head:
        raise ValueError("d_model must divide by n_head and n_head by n_kv_head")
    if d_ff is None:
        d_ff = 4 * d_model if not gated_mlp else int(8 * d_model / 3)
    head_dim = d_model // n_head
    kv = n_kv_head * head_dim
    b = int(bias)
    q_bias = int(bias or qkv_bias)
    attention = (d_model * d_model + q_bias * d_model) + 2 * (d_model * kv + q_bias * kv) + (d_model * d_model + b * d_model)
    n_in = 2 if gated_mlp else 1
    mlp = n_in * (d_model * d_ff + b * d_ff) + (d_ff * d_model + b * d_model)
    norm_size = d_model * (2 if norm == "layer" else 1)  # LayerNorm has a weight and a bias
    norms_per_layer = 2 * norm_size
    per_layer = attention + mlp + norms_per_layer
    embedding = vocab_size * d_model
    positions = learned_positions * d_model
    head = 0 if tie_embeddings else vocab_size * d_model
    total = embedding + positions + n_layer * per_layer + norm_size + head
    return {
        "embedding": embedding,
        "positions": positions,
        "attention": n_layer * attention,
        "mlp": n_layer * mlp,
        "norms": n_layer * norms_per_layer + norm_size,
        "head": head,
        "per_layer": per_layer,
        "non_embedding": total - embedding - positions - head,
        "total": total,
    }


# --- training memory ----------------------------------------------------------------------------------------
_RECIPES: dict[str, dict[str, float]] = {
    # bytes per parameter: weights, gradients, fp32 master copy, optimizer states
    "fp32_adamw": {"weights": 4, "grads": 4, "master": 0, "optimizer": 8},
    "mixed_adamw": {"weights": 2, "grads": 2, "master": 4, "optimizer": 8},
    "mixed_adamw_fp32_grads": {"weights": 2, "grads": 6, "master": 4, "optimizer": 8},  # + fp32 grad accumulation
    "bf16_adamw": {"weights": 2, "grads": 2, "master": 0, "optimizer": 4},
    "fp32_sgd_momentum": {"weights": 4, "grads": 4, "master": 0, "optimizer": 4},
    "inference_fp32": {"weights": 4, "grads": 0, "master": 0, "optimizer": 0},
    "inference_bf16": {"weights": 2, "grads": 0, "master": 0, "optimizer": 0},
    "inference_int8": {"weights": 1, "grads": 0, "master": 0, "optimizer": 0},
    "inference_int4": {"weights": 0.5, "grads": 0, "master": 0, "optimizer": 0},
}


def training_memory(n_params: float, *, recipe: str = "mixed_adamw", zero_stage: int = 0,
                    dp: int = 1, trainable_fraction: float = 1.0) -> dict[str, float]:
    """Bytes per device for weights, gradients, master weights and optimizer states (no activations).

    ``recipe`` is one of ``fp32_adamw`` (16 B/param), ``mixed_adamw`` (bf16 weights and gradients + fp32
    master weights and Adam moments: 16 B/param), ``mixed_adamw_fp32_grads`` (20 B/param),
    ``bf16_adamw`` (8), ``fp32_sgd_momentum`` (12) or ``inference_{fp32,bf16,int8,int4}``.
    ``zero_stage`` 1/2/3 shards optimizer states / + gradients / + weights across ``dp`` data-parallel
    devices. ``trainable_fraction`` < 1 models parameter-efficient fine-tuning (e.g. LoRA): only that
    fraction carries gradients, master weights and optimizer states, while all weights stay resident.
    """
    if recipe not in _RECIPES:
        raise ValueError(f"unknown recipe {recipe!r}; choose from {sorted(_RECIPES)}")
    if zero_stage not in (0, 1, 2, 3) or dp < 1:
        raise ValueError("zero_stage must be 0-3 and dp >= 1")
    r = _RECIPES[recipe]
    trainable = n_params * trainable_fraction
    out = {
        "weights": n_params * r["weights"] / (dp if zero_stage >= 3 else 1),
        "grads": trainable * r["grads"] / (dp if zero_stage >= 2 else 1),
        "master": trainable * r["master"] / (dp if zero_stage >= 1 else 1),
        "optimizer": trainable * r["optimizer"] / (dp if zero_stage >= 1 else 1),
    }
    out["total"] = sum(out.values())
    out["bytes_per_param"] = out["total"] / n_params
    return out


def activation_memory_bytes(*, seq_len: int, batch_size: int, d_model: int, n_layer: int, n_head: int,
                            recompute: Literal["none", "selective", "full"] = "none") -> float:
    """Activation memory of a GPT-style stack with 16-bit activations (Korthikanti et al. 2022).

    ``none``: ``L·s·b·h·(34 + 5·a·s/h)`` — the ``5·a·s²·b`` part is the attention score matrix, which is
    why long contexts explode memory. ``selective`` (recompute attention; what FlashAttention-style kernels
    effectively do): ``34·L·s·b·h``. ``full`` (keep only each layer's input): ``2·L·s·b·h``.
    """
    sbh = seq_len * batch_size * d_model
    if recompute == "none":
        per_layer = sbh * (34 + 5 * n_head * seq_len / d_model)
    elif recompute == "selective":
        per_layer = 34 * sbh
    elif recompute == "full":
        per_layer = 2 * sbh
    else:
        raise ValueError("recompute must be 'none', 'selective' or 'full'")
    return n_layer * per_layer


# --- compute and time ---------------------------------------------------------------------------------------
def training_flops(n_params: float, n_tokens: float, *, n_layer: int | None = None, seq_len: int | None = None,
                   d_model: int | None = None) -> float:
    """Training FLOPs ``≈ 6·N·D`` (forward 2N + backward 4N per token).

    Pass ``n_layer``, ``seq_len`` and ``d_model`` to add the attention-score term ``6·L·s·h`` per token
    (Kaplan et al. 2020), which matters once the context is long relative to ``d_model``.
    """
    per_token = 6 * n_params
    if n_layer and seq_len and d_model:
        per_token += 6 * n_layer * seq_len * d_model
    return per_token * n_tokens


def wall_clock_seconds(flops: float, *, peak_flops: float, mfu: float = 0.4, n_devices: int = 1) -> float:
    """Time for ``flops`` at a model-FLOPs utilization ``mfu`` (0.3–0.5 is typical for good LLM training)."""
    if not 0 < mfu <= 1:
        raise ValueError("mfu must be in (0, 1]")
    return flops / (peak_flops * mfu * n_devices)


def chinchilla_optimal(compute_flops: float, *, tokens_per_parameter: float = 20.0) -> dict[str, float]:
    """Compute-optimal model size and token count for a budget: ``C = 6·N·D`` with ``D = k·N`` (k ≈ 20)."""
    n = math.sqrt(compute_flops / (6 * tokens_per_parameter))
    return {"n_params": n, "n_tokens": tokens_per_parameter * n}


def tokens_per_param(n_tokens: float, n_params: float) -> float:
    """Training tokens per parameter (Chinchilla-optimal ≈ 20; small modern models are trained far beyond)."""
    return n_tokens / n_params


# --- language-model metrics ---------------------------------------------------------------------------------
def perplexity(loss_nats: float) -> float:
    """``exp(mean cross-entropy in nats/token)``: the effective number of equally likely next tokens."""
    return math.exp(loss_nats)


def bits_per_byte(loss_nats_per_token: float, n_tokens: int, n_bytes: int) -> float:
    """Tokenizer-independent loss: total bits needed to encode the text divided by its UTF-8 byte count.

    Use it to compare models with different tokenizers (per-token loss and perplexity are not comparable).
    """
    return loss_nats_per_token * n_tokens / (n_bytes * math.log(2))


# --- serving ------------------------------------------------------------------------------------------------
def kv_cache_bytes(*, n_layer: int, n_kv_head: int, head_dim: int, seq_len: int, batch_size: int = 1,
                   bytes_per_value: float = 2) -> float:
    """``2 (K and V) · L · H_kv · D_head · s · b · bytes`` — grows linearly with context and batch."""
    return 2 * n_layer * n_kv_head * head_dim * seq_len * batch_size * bytes_per_value


def max_concurrent_sequences(*, memory_bytes: float, weight_bytes: float, kv_bytes_per_sequence: float,
                             reserve_fraction: float = 0.1) -> int:
    """How many sequences fit next to the weights (``reserve_fraction`` kept for activations/fragmentation)."""
    free = memory_bytes * (1 - reserve_fraction) - weight_bytes
    return max(0, math.floor(free / kv_bytes_per_sequence))


def decode_seconds_per_token(*, weight_bytes: float, kv_bytes: float = 0.0, memory_bandwidth: float) -> float:
    """Lower bound on the time per decoding step: every step streams all weights (+ KV cache) from memory.

    The whole batch shares one read of the weights, which is why batching raises throughput almost for free
    until compute (or KV-cache memory) becomes the limit.
    """
    return (weight_bytes + kv_bytes) / memory_bandwidth


def prefill_seconds(*, n_params: float, prompt_tokens: int, peak_flops: float, mfu: float = 0.5) -> float:
    """Compute-bound estimate of time-to-first-token work: ``2·N`` FLOPs per prompt token."""
    return 2 * n_params * prompt_tokens / (peak_flops * mfu)


# --- hardware reference points ------------------------------------------------------------------------------
@dataclass(frozen=True)
class Accelerator:
    """Public spec-sheet numbers for one chip (dense bf16; check the vendor page for your exact SKU)."""

    name: str
    bf16_flops: float
    memory_bytes: float
    memory_bandwidth: float  # bytes / second
    source: str


ACCELERATORS: dict[str, Accelerator] = {
    "nvidia-l4": Accelerator("NVIDIA L4", 121e12, 24e9, 300e9,
                             "https://www.nvidia.com/en-us/data-center/l4/"),
    "nvidia-a100-80gb": Accelerator("NVIDIA A100 80GB SXM", 312e12, 80e9, 2.039e12,
                                    "https://www.nvidia.com/en-us/data-center/a100/"),
    "nvidia-h100-sxm": Accelerator("NVIDIA H100 SXM", 989e12, 80e9, 3.35e12,
                                   "https://www.nvidia.com/en-us/data-center/h100/"),
    "tpu-v5e": Accelerator("Cloud TPU v5e", 197e12, 16e9, 819e9,
                           "https://cloud.google.com/tpu/docs/v5e"),
    "tpu-v5p": Accelerator("Cloud TPU v5p", 459e12, 95 * 2**30, 2.765e12,
                           "https://cloud.google.com/tpu/docs/v5p"),
    "tpu-v6e": Accelerator("Cloud TPU v6e (Trillium)", 918e12, 32e9, 1.638e12,
                           "https://cloud.google.com/tpu/docs/v6e"),
}


# --- formatting ---------------------------------------------------------------------------------------------
def human_bytes(n: float, *, binary: bool = False, digits: int = 1) -> str:
    """``112000000000`` → ``'112.0 GB'`` (or ``'104.3 GiB'`` with ``binary=True``)."""
    base = 1024 if binary else 1000
    units = ["B", "KiB", "MiB", "GiB", "TiB", "PiB"] if binary else ["B", "KB", "MB", "GB", "TB", "PB"]
    value, unit = float(n), units[0]
    for unit in units:
        if abs(value) < base or unit == units[-1]:
            break
        value /= base
    return f"{int(value)} B" if unit == "B" else f"{value:.{digits}f} {unit}"


def human_count(n: float, *, digits: int = 1) -> str:
    """``134_515_008`` → ``'134.5M'``; ``8.03e9`` → ``'8.0B'``."""
    for threshold, suffix in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(n) >= threshold:
            return f"{n / threshold:.{digits}f}{suffix}"
    return f"{n:.0f}"
