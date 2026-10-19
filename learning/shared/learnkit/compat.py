"""Compatibility shims for the pinned library versions on CPU-only machines.

``ensure_trl_cpu_support()``
    TRL 1.15's ``SFTTrainer``, ``DPOTrainer`` and ``GRPOTrainer`` always patch the policy (and reference) model
    with a *fused LM head* (``trl.trainer.utils.add_fused_lm_head``): instead of materializing the
    ``(batch, seq_len, vocab)`` logits, the forward pass returns per-token log-probabilities computed by
    ``trl.kernels.ChunkedLogProbFunction`` — a **Triton** kernel. Triton ships with the CUDA builds of PyTorch on
    Linux but not with the CPU-only wheels this curriculum installs, so ``trl.trainer.utils`` silently falls back
    to ``_ChunkedLogProbFunction = None`` and every ``trainer.train()`` dies on the first step with
    ``AttributeError: 'NoneType' object has no attribute 'apply'``.

    The shim installs :class:`TorchChunkedLogProbFunction`, a pure-PyTorch implementation with the same ``apply``
    signature and the same outputs (log-probabilities, entropy, ``log(sum p²)``, mean logit, top-1 flag). It
    materializes the logits one token chunk at a time and lets autograd derive the backward pass. It is a no-op
    when the Triton kernel imported successfully (GPU machines), so notebooks can call it unconditionally::

        import learnkit
        from learnkit.compat import ensure_trl_cpu_support

        ensure_trl_cpu_support()          # before building any TRL trainer

    Also pass ``bf16=False`` (TRL configs default to ``bf16=True`` unless ``fp16`` is set) and ``use_cpu=True`` to
    TRL configs on CPU so runs are float32-exact and reproducible.

The lesson for AI engineers: a minor-version bump of a training library can quietly add a hard dependency on a
GPU-only kernel. Pin versions, smoke-test the exact training entry point on the hardware you will use, and keep
a reference implementation around to compare optimized kernels against (``tests/test_compat.py`` does exactly that).
"""

from __future__ import annotations

import importlib
from typing import Any

OPTIONAL_OUTPUTS: tuple[str, ...] = ("entropy", "log_sum_sq_probs", "mean_logits", "is_top1")
"""Per-token outputs besides the log-probabilities (the names TRL's kernel uses)."""

TOKEN_CHUNK_SIZE = 1024
"""Tokens per logits tile: bounds the fallback's peak memory at ``TOKEN_CHUNK_SIZE × vocab`` float32 values."""

__all__ = [
    "OPTIONAL_OUTPUTS",
    "TOKEN_CHUNK_SIZE",
    "TorchChunkedLogProbFunction",
    "chunked_log_probs",
    "ensure_trl_cpu_support",
    "trl_cpu_shim_active",
]


def chunked_log_probs(
    hidden: Any,
    weight: Any,
    bias: Any | None,
    targets: Any,
    temperature: float = 1.0,
    final_logit_softcapping: float | None = None,
    logit_scale: float = 1.0,
    outputs: tuple[str, ...] = OPTIONAL_OUTPUTS,
    *,
    token_chunk_size: int = TOKEN_CHUNK_SIZE,
) -> tuple[Any, Any | None, Any | None, Any | None, Any | None]:
    """Per-token statistics of the next-token distribution ``softmax(transform(hidden @ weight.T + bias))``.

    ``transform(z) = softcap · tanh(z · logit_scale / softcap) / temperature`` (no ``tanh`` when
    ``final_logit_softcapping`` is ``None``), exactly as in TRL's Triton kernel.

    Args:
        hidden: ``[N, H]`` final hidden states of the tokens to score.
        weight: ``[V, H]`` LM-head (unembedding) matrix.
        bias: ``[V]`` LM-head bias or ``None``.
        targets: ``[N]`` integer next-token labels.
        temperature, final_logit_softcapping, logit_scale: the logit transform above.
        outputs: which of :data:`OPTIONAL_OUTPUTS` to compute; the others are returned as ``None``.
        token_chunk_size: tokens per logits tile (memory bound only; results do not depend on it).

    Returns:
        ``(log_probs, entropy, log_sum_sq_probs, mean_logits, is_top1)``, each ``[N]`` (float32, ``is_top1`` bool).
        ``log_probs`` and ``entropy`` are differentiable; the last three are detached, as in TRL.
    """
    import torch
    import torch.nn.functional as F

    # "log_probs" is always computed; TRL lists it in ``outputs`` too, so accept it
    unknown = set(outputs) - set(OPTIONAL_OUTPUTS) - {"log_probs"}
    if unknown:
        raise ValueError(f"unknown outputs {sorted(unknown)}; choose from {('log_probs', *OPTIONAL_OUTPUTS)}")
    if token_chunk_size < 1:
        raise ValueError("token_chunk_size must be >= 1")

    pieces: dict[str, list[Any]] = {name: [] for name in ("log_probs", *OPTIONAL_OUTPUTS)}
    n_tokens = hidden.shape[0]
    # range(0, max(N, 1)) runs once on an empty batch so the outputs stay connected to the graph (TRL relies on an
    # all-masked micro-batch contributing a differentiable zero).
    for start in range(0, max(n_tokens, 1), token_chunk_size):
        stop = start + token_chunk_size
        z = F.linear(hidden[start:stop], weight, bias).float() * logit_scale
        if final_logit_softcapping is not None:
            z = final_logit_softcapping * torch.tanh(z / final_logit_softcapping)
        z = z / temperature
        log_p = z - torch.logsumexp(z, dim=-1, keepdim=True)
        chunk_targets = targets[start:stop]
        pieces["log_probs"].append(log_p.gather(-1, chunk_targets.unsqueeze(-1)).squeeze(-1))
        if "entropy" in outputs:
            pieces["entropy"].append(-(log_p.exp() * log_p).sum(dim=-1))
        with torch.no_grad():
            if "log_sum_sq_probs" in outputs:
                pieces["log_sum_sq_probs"].append(torch.logsumexp(2 * log_p, dim=-1))
            if "mean_logits" in outputs:
                pieces["mean_logits"].append(z.mean(dim=-1))
            if "is_top1" in outputs:
                # argmax returns the first maximum: a tie with an earlier token is not a top-1 hit (same as TRL)
                pieces["is_top1"].append(z.argmax(dim=-1) == chunk_targets)

    def joined(name: str) -> Any | None:
        if name != "log_probs" and name not in outputs:
            return None
        return torch.cat(pieces[name]) if len(pieces[name]) > 1 else pieces[name][0]

    return (
        joined("log_probs"),
        joined("entropy"),
        joined("log_sum_sq_probs"),
        joined("mean_logits"),
        joined("is_top1"),
    )


class TorchChunkedLogProbFunction:
    """Drop-in replacement for ``trl.kernels.ChunkedLogProbFunction`` written in plain PyTorch.

    ``apply`` has the kernel's positional signature ``(hidden, weight, bias, targets, temperature, chunk_size,
    final_logit_softcapping, logit_scale, outputs)``; ``chunk_size`` (the kernel's vocabulary tile width) is
    accepted and ignored because the fallback tiles over tokens instead.
    """

    @staticmethod
    def apply(
        hidden: Any,
        weight: Any,
        bias: Any | None,
        targets: Any,
        temperature: float,
        chunk_size: int | None = None,  # noqa: ARG004 - kept for signature compatibility with the Triton kernel
        final_logit_softcapping: float | None = None,
        logit_scale: float = 1.0,
        outputs: tuple[str, ...] = OPTIONAL_OUTPUTS,
    ) -> tuple[Any, Any | None, Any | None, Any | None, Any | None]:
        return chunked_log_probs(
            hidden,
            weight,
            bias,
            targets,
            temperature=temperature,
            final_logit_softcapping=final_logit_softcapping,
            logit_scale=logit_scale,
            outputs=tuple(outputs),
        )


def trl_cpu_shim_active() -> bool:
    """True when TRL is importable and its fused LM head currently uses :class:`TorchChunkedLogProbFunction`."""
    try:
        utils = importlib.import_module("trl.trainer.utils")
    except ImportError:
        return False
    return getattr(utils, "_ChunkedLogProbFunction", None) is TorchChunkedLogProbFunction


def ensure_trl_cpu_support(*, verbose: bool = True) -> bool:
    """Make TRL's SFT / DPO / GRPO trainers run on CPU-only PyTorch. Safe to call repeatedly.

    Returns ``True`` if the pure-PyTorch fallback is active after the call (installed now or earlier) and
    ``False`` when nothing needed patching: TRL is not installed, its Triton kernel imported fine (GPU build), or
    a future TRL version renamed the hook (in which case TRL is left untouched).
    """
    try:
        utils = importlib.import_module("trl.trainer.utils")
    except ImportError:
        return False
    current = getattr(utils, "_ChunkedLogProbFunction", "missing")
    if current is TorchChunkedLogProbFunction:
        return True
    if current is not None:
        return False
    utils._ChunkedLogProbFunction = TorchChunkedLogProbFunction  # type: ignore[attr-defined]
    if verbose:
        print(
            "learnkit.compat: TRL's Triton log-prob kernel is unavailable with CPU-only PyTorch; "
            "installed the pure-PyTorch fallback (same outputs, slower, CPU-friendly)."
        )
    return True
