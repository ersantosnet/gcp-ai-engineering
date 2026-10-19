"""Folder 06 · Notebook 02 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 06-attention-and-transformers/challenges/solutions/02_solutions.py

- Challenge 1 — Multi-Head Self-Attention from Scratch: implement multi-head attention using tensor reshapes
  and verify numerical parity against both `F.scaled_dot_product_attention` and PyTorch's `nn.MultiheadAttention`
  with weight copying (atol < 1e-5).
- Challenge 2 — Causal Mask Equivalence & Padding Invariance Proof: prove that explicit boolean lower-triangular
  masks match `is_causal=True` bit-for-bit, teach the opposite boolean mask conventions (SDPA True=keep vs MHA
  True=ignore), and prove padding invariance (masked padded tokens do not corrupt valid token representations).
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)

import matplotlib
import torch
import torch.nn as nn
import torch.nn.functional as F

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Multi-Head Self-Attention From Scratch
# ---------------------------------------------------------------------------------------------------------------------
class MultiHeadAttentionFromScratch(nn.Module):
    """Multi-Head Attention from scratch with reshapes and support for causal / padding masks."""

    def __init__(self, embed_dim: int, num_heads: int, bias: bool = True) -> None:
        super().__init__()
        if embed_dim % num_heads != 0:
            raise ValueError(f"embed_dim ({embed_dim}) must be divisible by num_heads ({num_heads})")

        self.embed_dim = embed_dim
        self.num_heads = num_heads
        self.head_dim = embed_dim // num_heads

        # Projections
        self.w_q = nn.Linear(embed_dim, embed_dim, bias=bias)
        self.w_k = nn.Linear(embed_dim, embed_dim, bias=bias)
        self.w_v = nn.Linear(embed_dim, embed_dim, bias=bias)
        self.out_proj = nn.Linear(embed_dim, embed_dim, bias=bias)

    def forward(
        self,
        x: torch.Tensor,
        is_causal: bool = False,
        attn_mask: torch.Tensor | None = None,
    ) -> torch.Tensor:
        """Forward pass.

        Args:
            x: Input tensor of shape (batch_size, seq_len, embed_dim).
            is_causal: Whether to apply a causal lower-triangular mask.
            attn_mask: Optional boolean or additive mask.

        Returns:
            Output tensor of shape (batch_size, seq_len, embed_dim).
        """
        b, t, c = x.shape

        # 1. Project and reshape to (B, H, T, D)
        q = self.w_q(x).view(b, t, self.num_heads, self.head_dim).transpose(1, 2)
        k = self.w_k(x).view(b, t, self.num_heads, self.head_dim).transpose(1, 2)
        v = self.w_v(x).view(b, t, self.num_heads, self.head_dim).transpose(1, 2)

        # 2. Scaled dot-product scores: (B, H, T, T)
        scale = 1.0 / (self.head_dim**0.5)
        scores = (q @ k.transpose(-2, -1)) * scale

        # 3. Apply causal mask if requested
        if is_causal:
            causal_mask = torch.triu(torch.ones(t, t, device=x.device, dtype=torch.bool), diagonal=1)
            scores = scores.masked_fill(causal_mask, float("-inf"))

        # 4. Apply additional attention mask if provided
        if attn_mask is not None:
            if attn_mask.dtype == torch.bool:
                # If boolean mask matches MHA convention (True = ignore)
                scores = scores.masked_fill(attn_mask, float("-inf"))
            else:
                # Additive mask
                scores = scores + attn_mask

        # 5. Softmax and value aggregation
        attn_weights = F.softmax(scores, dim=-1)
        out = attn_weights @ v  # (B, H, T, D)

        # 6. Merge heads and project back: (B, T, C)
        out = out.transpose(1, 2).contiguous().view(b, t, c)
        return self.out_proj(out)


def challenge_1() -> None:
    """Verify from-scratch MHA against F.scaled_dot_product_attention and nn.MultiheadAttention."""
    print("--- Challenge 1: Multi-Head Attention Verification ---")
    b, t, embed_dim, num_heads = 2, 8, 64, 4
    x = torch.randn(b, t, embed_dim)

    # 1. Instantiate PyTorch's native nn.MultiheadAttention
    mha_native = nn.MultiheadAttention(embed_dim, num_heads, bias=True, batch_first=True)

    # 2. Instantiate our from-scratch module and copy weights exactly
    mha_scratch = MultiHeadAttentionFromScratch(embed_dim, num_heads, bias=True)

    with torch.no_grad():
        # Split in_proj_weight (3*E, E) into W_q, W_k, W_v
        w_q, w_k, w_v = mha_native.in_proj_weight.chunk(3, dim=0)
        b_q, b_k, b_v = mha_native.in_proj_bias.chunk(3, dim=0)

        mha_scratch.w_q.weight.copy_(w_q)
        mha_scratch.w_k.weight.copy_(w_k)
        mha_scratch.w_v.weight.copy_(w_v)
        mha_scratch.w_q.bias.copy_(b_q)
        mha_scratch.w_k.bias.copy_(b_k)
        mha_scratch.w_v.bias.copy_(b_v)

        mha_scratch.out_proj.weight.copy_(mha_native.out_proj.weight)
        mha_scratch.out_proj.bias.copy_(mha_native.out_proj.bias)

    # Test non-causal parity
    out_native, _ = mha_native(x, x, x, need_weights=False)
    out_scratch = mha_scratch(x, is_causal=False)
    diff_non_causal = (out_scratch - out_native).abs().max().item()
    print(f"Non-causal max absolute difference vs nn.MultiheadAttention: {diff_non_causal:.3e}")
    learnkit.check(diff_non_causal < 1e-5, f"Non-causal diff {diff_non_causal:.3e} must be < 1e-5")

    # Test causal parity
    # Note: nn.MultiheadAttention uses boolean mask where True = IGNORE
    causal_mask_mha = torch.triu(torch.ones(t, t, dtype=torch.bool), diagonal=1)
    out_native_causal, _ = mha_native(x, x, x, attn_mask=causal_mask_mha, need_weights=False)
    out_scratch_causal = mha_scratch(x, is_causal=True)
    diff_causal = (out_scratch_causal - out_native_causal).abs().max().item()
    print(f"Causal max absolute difference vs nn.MultiheadAttention: {diff_causal:.3e}")
    learnkit.check(diff_causal < 1e-5, f"Causal diff {diff_causal:.3e} must be < 1e-5")

    # Test parity with F.scaled_dot_product_attention
    q = mha_scratch.w_q(x).view(b, t, num_heads, embed_dim // num_heads).transpose(1, 2)
    k = mha_scratch.w_k(x).view(b, t, num_heads, embed_dim // num_heads).transpose(1, 2)
    v = mha_scratch.w_v(x).view(b, t, num_heads, embed_dim // num_heads).transpose(1, 2)
    sdpa_out = F.scaled_dot_product_attention(q, k, v, is_causal=True)
    sdpa_full = mha_scratch.out_proj(sdpa_out.transpose(1, 2).contiguous().view(b, t, embed_dim))
    diff_sdpa = (out_scratch_causal - sdpa_full).abs().max().item()
    print(f"Causal max absolute difference vs F.scaled_dot_product_attention: {diff_sdpa:.3e}")
    learnkit.check(diff_sdpa < 1e-5, f"SDPA diff {diff_sdpa:.3e} must be < 1e-5")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Mask Equivalence & Padding Invariance Proof
# ---------------------------------------------------------------------------------------------------------------------
def challenge_2() -> None:
    """Verify bidirectional vs causal mask equivalence and padding invariance."""
    print("\n--- Challenge 2: Mask Equivalence & Padding Invariance ---")
    b, t, embed_dim, num_heads = 2, 6, 32, 2
    head_dim = embed_dim // num_heads
    x = torch.randn(b, t, embed_dim)

    q = x.view(b, t, num_heads, head_dim).transpose(1, 2)
    k = x.view(b, t, num_heads, head_dim).transpose(1, 2)
    v = x.view(b, t, num_heads, head_dim).transpose(1, 2)

    # 1. SDPA boolean mask convention: True = KEEP (attend), False = IGNORE
    # Lower triangular mask: diagonal=0 has True on lower triangle
    sdpa_bool_mask = torch.tril(torch.ones(t, t, dtype=torch.bool))
    out_sdpa_explicit_mask = F.scaled_dot_product_attention(q, k, v, attn_mask=sdpa_bool_mask)
    out_sdpa_is_causal = F.scaled_dot_product_attention(q, k, v, is_causal=True)

    diff_causal_equiv = (out_sdpa_explicit_mask - out_sdpa_is_causal).abs().max().item()
    print(f"SDPA explicit tril mask vs is_causal=True max diff: {diff_causal_equiv:.3e}")
    learnkit.check(diff_causal_equiv < 1e-6, "Explicit lower-triangular mask equals is_causal=True exactly")

    # 2. Padding Invariance Proof
    # Sequence 1: 4 valid tokens. Sequence 2: 7 valid tokens. Max length: 7.
    valid_len_1 = 4
    total_len = 7
    d = 16

    x1_unpadded = torch.randn(1, valid_len_1, d)
    x2 = torch.randn(1, total_len, d)

    # Pad x1 with 3 zeros to reach total_len
    x1_padded = torch.cat([x1_unpadded, torch.zeros(1, total_len - valid_len_1, d)], dim=1)
    batch = torch.cat([x1_padded, x2], dim=0)  # (2, 7, d)

    # Key padding mask: True for valid tokens in SDPA boolean mask format (B, 1, 1, S_k)
    key_keep_mask = torch.tensor([
        [True] * valid_len_1 + [False] * (total_len - valid_len_1),
        [True] * total_len,
    ]).unsqueeze(1).unsqueeze(1)  # (2, 1, 1, 7)

    # Query, Key, Value for unpadded x1
    q1 = x1_unpadded.unsqueeze(1)
    out_x1_clean = F.scaled_dot_product_attention(q1, q1, q1)

    # Query, Key, Value for padded batch
    q_b = batch.unsqueeze(1)

    # Attend WITH key padding mask
    out_batch_masked = F.scaled_dot_product_attention(q_b, q_b, q_b, attn_mask=key_keep_mask)

    # Attend WITHOUT key padding mask
    out_batch_unmasked = F.scaled_dot_product_attention(q_b, q_b, q_b)

    # Difference on the first valid_len_1 tokens of sequence 1
    diff_with_mask = (out_batch_masked[0, 0, :valid_len_1] - out_x1_clean[0, 0]).abs().max().item()
    diff_without_mask = (out_batch_unmasked[0, 0, :valid_len_1] - out_x1_clean[0, 0]).abs().max().item()

    print(f"Padded WITH mask vs unpadded valid tokens diff: {diff_with_mask:.3e}")
    print(f"Padded WITHOUT mask vs unpadded valid tokens diff: {diff_without_mask:.3e}")

    # Assertions
    learnkit.check(diff_with_mask < 1e-5, f"Masked padded output ({diff_with_mask:.3e}) must match unpadded within 1e-5")
    learnkit.check(diff_without_mask > 0.01, f"Unmasked padded output ({diff_without_mask:.3e}) must diverge due to padding leakage (> 0.01)")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ Notebook 02 challenge solutions passed")
