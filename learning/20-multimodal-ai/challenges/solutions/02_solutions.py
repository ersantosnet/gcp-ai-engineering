"""Folder 20 · Notebook 02 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 20-multimodal-ai/challenges/solutions/02_solutions.py

- Challenge 1 — Cross-Attention Token Resampler (Perceiver/Flamingo): compress N_v=64 visual patch
  tokens down to K=8 fixed learnable latent tokens using Multihead Cross-Attention, achieving an
  8x compression factor while preserving gradient backpropagation.
- Challenge 2 — Vectorized Masked Sequence Loss with Causal Shifting: implement vectorized cross-entropy
  loss with causal target shifting (labels[:, 1:] vs logits[:, :-1]) and loss masking (-100) on all
  visual and prompt positions, verifying exact parity against PyTorch nn.CrossEntropyLoss.
"""

from __future__ import annotations

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)
import matplotlib
import torch
import torch.nn as nn
import torch.nn.functional as F

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Cross-Attention Token Resampler (Perceiver-style Token Compressor)
# ---------------------------------------------------------------------------------------------------------------------
class PerceiverResampler(nn.Module):
    """Compresses variable visual tokens (B, N_v, d_v) into fixed latent tokens (B, K, d_llm).

    Used in Flamingo (Alayrac et al., 2022) and BLIP-2 Q-Former.
    """

    def __init__(self, num_latents: int = 8, d_v: int = 64, d_llm: int = 64, num_heads: int = 4):
        super().__init__()
        self.num_latents = num_latents
        self.d_llm = d_llm
        # Learnable latent queries: (1, K, d_llm)
        self.latents = nn.Parameter(torch.randn(1, num_latents, d_llm) * 0.02)

        # Cross-attention: queries = latents, keys/values = projected visual tokens
        self.visual_proj = nn.Linear(d_v, d_llm)
        self.ln_latents = nn.LayerNorm(d_llm)
        self.ln_visual = nn.LayerNorm(d_llm)
        self.cross_attn = nn.MultiheadAttention(d_llm, num_heads, batch_first=True)

        # Feed-forward network
        self.ln_ffn = nn.LayerNorm(d_llm)
        self.ffn = nn.Sequential(
            nn.Linear(d_llm, d_llm * 2),
            nn.GELU(),
            nn.Linear(d_llm * 2, d_llm),
        )

    def forward(self, visual_tokens: torch.Tensor) -> torch.Tensor:
        b = visual_tokens.shape[0]
        # Project visual tokens into d_llm
        kv = self.ln_visual(self.visual_proj(visual_tokens))  # (B, N_v, d_llm)

        # Expand learnable latent queries to batch size: (B, K, d_llm)
        q = self.ln_latents(self.latents.expand(b, -1, -1))

        # Cross-attention: Q attend to KV
        attn_out, _ = self.cross_attn(query=q, key=kv, value=kv)
        x = q + attn_out

        # FFN with residual
        x = x + self.ffn(self.ln_ffn(x))
        return x


def challenge_1() -> None:
    print("\n--- Challenge 1: Cross-Attention Token Resampler ---")
    b, n_v, d_v, k, d_llm = 4, 64, 64, 8, 64
    resampler = PerceiverResampler(num_latents=k, d_v=d_v, d_llm=d_llm)

    visual_features = torch.randn(b, n_v, d_v, requires_grad=True)
    compressed_tokens = resampler(visual_features)

    learnkit.check(
        compressed_tokens.shape == (b, k, d_llm),
        f"Compressed output shape is {tuple(compressed_tokens.shape)} (expected {(b, k, d_llm)})",
    )

    # Verify compression factor: 64 tokens -> 8 tokens (8x token reduction)
    compression_factor = n_v / k
    learnkit.check(compression_factor == 8.0, f"Token sequence compressed by {compression_factor:.0f}x")

    # Verify backpropagation through cross-attention to visual features
    loss = compressed_tokens.sum()
    loss.backward()
    learnkit.check(
        visual_features.grad is not None and not torch.isnan(visual_features.grad).any(),
        "Gradients propagate cleanly through cross-attention back to raw visual features",
    )
    print("✅ Challenge 1 passed: Perceiver Resampler verified.")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Vectorized Masked Sequence Loss with Causal Shifting
# ---------------------------------------------------------------------------------------------------------------------
def compute_multimodal_loss_vectorized(
    logits: torch.Tensor,
    input_ids: torch.Tensor,
    n_visual: int,
    prompt_len: int,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Vectorized causal cross-entropy loss with visual and prompt token masking.

    Args:
        logits: Tensor of shape (B, S, V) where S = n_visual + text_len.
        input_ids: Tensor of shape (B, text_len).
        n_visual: Number of visual prefix tokens.
        prompt_len: Number of prompt tokens before the target answer.

    Returns:
        Tuple of (custom vectorized loss, PyTorch nn.CrossEntropyLoss reference).
    """
    v = logits.shape[-1]

    # Only logits from text positions are evaluated: (B, text_len, V)
    text_logits = logits[:, n_visual:]

    # Causal shifting: logits at position t predict token at position t + 1
    shift_logits = text_logits[:, :-1, :].contiguous()  # (B, text_len - 1, V)
    shift_labels = input_ids[:, 1:].contiguous().clone()  # (B, text_len - 1)

    # Mask prompt tokens with -100 (so loss is ONLY computed on answer tokens)
    # The first (prompt_len - 1) shifted tokens are prompt tokens
    shift_labels[:, : prompt_len - 1] = -100

    # 1. Custom vectorized computation
    log_probs = F.log_softmax(shift_logits, dim=-1)  # (B, T, V)
    valid_mask = shift_labels != -100
    safe_labels = torch.where(valid_mask, shift_labels, torch.zeros_like(shift_labels))
    nll = -log_probs.gather(dim=-1, index=safe_labels.unsqueeze(-1)).squeeze(-1)
    custom_loss = (nll * valid_mask).sum() / valid_mask.sum().clamp(min=1)

    # 2. PyTorch reference
    ce_loss_fn = nn.CrossEntropyLoss(ignore_index=-100)
    ref_loss = ce_loss_fn(shift_logits.view(-1, v), shift_labels.view(-1))

    return custom_loss, ref_loss


def challenge_2() -> None:
    print("\n--- Challenge 2: Vectorized Masked Sequence Loss ---")
    b, v = 2, 32
    n_visual = 16
    prompt_len = 5  # [<bos>, what, color, is, it]
    answer_len = 3  # [red, <eos>, <pad>]
    text_len = prompt_len + answer_len
    seq_len = n_visual + text_len

    logits = torch.randn(b, seq_len, v, requires_grad=True)
    input_ids = torch.randint(1, v, (b, text_len))

    custom_loss, ref_loss = compute_multimodal_loss_vectorized(logits, input_ids, n_visual, prompt_len)
    parity_diff = (custom_loss - ref_loss).abs().item()

    print(f"Custom vectorized loss: {custom_loss.item():.6f}")
    print(f"PyTorch reference loss: {ref_loss.item():.6f}")
    print(f"Parity error |Δ|:       {parity_diff:.3e}")

    learnkit.check(parity_diff < 1e-6, "Vectorized multimodal loss matches PyTorch nn.CrossEntropyLoss(ignore_index=-100)")
    print("✅ Challenge 2 passed: Vectorized Masked Sequence Loss verified.")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("\n✅ All Folder 20 Notebook 02 challenge solutions passed successfully!")
