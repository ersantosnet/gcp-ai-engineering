"""Folder 06 · Notebook 03 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 06-attention-and-transformers/challenges/solutions/03_solutions.py

- Challenge 1 — Rotary Position Embeddings (RoPE) Invariance Proof: prove mathematically and numerically that
  the RoPE dot-product score between positions m and n depends strictly on the relative distance (m - n),
  remaining invariant to arbitrary coordinate shifts (m + delta, n + delta) within 1e-5.
- Challenge 2 — Bidirectional Permutation Equivariance vs Causal Order Leakage & Block Sizing:
  prove that a position-free bidirectional transformer block is strictly permutation equivariant (diff < 1e-6),
  demonstrate how a causal mask destroys equivariance by leaking token order (diff > 0.1), and verify exact
  closed-form parameter counts for a modern Pre-RMSNorm + SwiGLU transformer block.
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)

import matplotlib
import torch
import torch.nn as nn
import torch.nn.functional as F
from learnkit.models import apply_rope, rope_frequencies

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: RoPE Relative Position Invariance Proof
# ---------------------------------------------------------------------------------------------------------------------
def challenge_1() -> None:
    """Prove that RoPE dot-product attention scores depend strictly on relative displacement (m - n)."""
    print("--- Challenge 1: RoPE Relative Position Invariance Proof ---")
    head_dim = 64
    context_length = 256
    cos, sin = rope_frequencies(head_dim, context_length=context_length, theta=10_000.0)

    # In 2D / complex representation, multiplying by e^(i*m*theta) and taking the Hermitian inner product yields:
    # <R_m q, R_n k> = Re((q e^(i*m*theta))* (k e^(i*n*theta))) = Re(q* k e^(i*(n-m)*theta))
    # which depends purely on (n - m). We verify this in rotate-half multi-head dimensions across several offsets.

    offsets_to_test = [
        (10, 4, 25),   # m=10, n=4, delta=25 -> (m+delta=35, n+delta=29), diff = 6
        (50, 20, 100), # m=50, n=20, delta=100 -> (m+delta=150, n+delta=120), diff = 30
        (7, 7, 42),    # m=7, n=7, delta=42 -> same position, diff = 0
    ]

    for m, n, delta in offsets_to_test:
        q = torch.randn(1, 1, 1, head_dim)
        k = torch.randn(1, 1, 1, head_dim)

        # Baseline: positions m and n
        q_m = apply_rope(q, cos[m : m + 1], sin[m : m + 1])
        k_n = apply_rope(k, cos[n : n + 1], sin[n : n + 1])
        score_base = (q_m * k_n).sum().item()

        # Shifted: positions m+delta and n+delta
        m_shift, n_shift = m + delta, n + delta
        q_shift = apply_rope(q, cos[m_shift : m_shift + 1], sin[m_shift : m_shift + 1])
        k_shift = apply_rope(k, cos[n_shift : n_shift + 1], sin[n_shift : n_shift + 1])
        score_shift = (q_shift * k_shift).sum().item()

        diff = abs(score_base - score_shift)
        rel_diff = diff / max(abs(score_base), 1e-12)
        print(f"Displacement (m={m}, n={n}, delta={delta}) -> diff: {diff:.3e} (rel: {rel_diff:.3e})")
        learnkit.check(diff < 1e-5, f"RoPE score shift invariance ({diff:.3e}) must be < 1e-5")

    # Verify 2D complex analytic identity directly:
    theta = 0.42
    m_idx, n_idx, d_idx = 8, 3, 12
    # 2D query and key
    q2 = torch.tensor([1.2, -0.7])
    k2 = torch.tensor([0.5, 1.8])

    def rot_2d(vec: torch.Tensor, pos: int, th: float) -> torch.Tensor:
        angle = pos * th
        c, s = torch.cos(torch.tensor(angle)), torch.sin(torch.tensor(angle))
        return torch.tensor([vec[0] * c - vec[1] * s, vec[0] * s + vec[1] * c])

    r_base = (rot_2d(q2, m_idx, theta) * rot_2d(k2, n_idx, theta)).sum().item()
    r_shift = (rot_2d(q2, m_idx + d_idx, theta) * rot_2d(k2, n_idx + d_idx, theta)).sum().item()
    diff_2d = abs(r_base - r_shift)
    print(f"2-D analytical complex rotation diff: {diff_2d:.3e}")
    learnkit.check(diff_2d < 1e-6, "2D complex RoPE dot product is strictly invariant under coordinate shift")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Permutation Equivariance vs Causal Order Leakage & Block Sizing
# ---------------------------------------------------------------------------------------------------------------------
class ModernTransformerBlock(nn.Module):
    """Pre-RMSNorm Transformer Block with SwiGLU MLP and configurable causality."""

    def __init__(
        self,
        d_model: int,
        n_head: int,
        n_kv_head: int | None = None,
        d_ff: int | None = None,
        causal: bool = False,
    ) -> None:
        super().__init__()
        self.d_model = d_model
        self.n_head = n_head
        self.n_kv_head = n_head if n_kv_head is None else n_kv_head
        self.head_dim = d_model // n_head
        self.d_ff = int(8 * d_model / 3) if d_ff is None else d_ff
        self.causal = causal

        # Pre-normalization layers
        self.norm1 = nn.RMSNorm(d_model)
        self.norm2 = nn.RMSNorm(d_model)

        # Attention projections (no biases in modern Llama/DeepSeek blocks)
        self.q_proj = nn.Linear(d_model, n_head * self.head_dim, bias=False)
        self.k_proj = nn.Linear(d_model, self.n_kv_head * self.head_dim, bias=False)
        self.v_proj = nn.Linear(d_model, self.n_kv_head * self.head_dim, bias=False)
        self.o_proj = nn.Linear(n_head * self.head_dim, d_model, bias=False)

        # SwiGLU MLP: intermediate_size = d_ff
        self.w_gate = nn.Linear(d_model, self.d_ff, bias=False)
        self.w_up = nn.Linear(d_model, self.d_ff, bias=False)
        self.w_down = nn.Linear(self.d_ff, d_model, bias=False)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        b, t, _ = x.shape

        # 1. Attention sub-layer with Pre-RMSNorm
        h = self.norm1(x)
        q = self.q_proj(h).view(b, t, self.n_head, self.head_dim).transpose(1, 2)
        k = self.k_proj(h).view(b, t, self.n_kv_head, self.head_dim).transpose(1, 2)
        v = self.v_proj(h).view(b, t, self.n_kv_head, self.head_dim).transpose(1, 2)

        # If GQA, repeat k and v heads
        if self.n_head != self.n_kv_head:
            rep = self.n_head // self.n_kv_head
            k = k.repeat_interleave(rep, dim=1)
            v = v.repeat_interleave(rep, dim=1)

        attn_out = F.scaled_dot_product_attention(q, k, v, is_causal=self.causal)
        attn_out = attn_out.transpose(1, 2).contiguous().view(b, t, self.d_model)
        x = x + self.o_proj(attn_out)

        # 2. SwiGLU sub-layer with Pre-RMSNorm: W_down( SiLU(x * W_gate) * (x * W_up) )
        h2 = self.norm2(x)
        mlp_out = self.w_down(F.silu(self.w_gate(h2)) * self.w_up(h2))
        return x + mlp_out


def challenge_2() -> None:
    """Verify bidirectional permutation equivariance vs causal leakage and block param counts."""
    print("\n--- Challenge 2: Permutation Equivariance & Block Sizing ---")
    d_model, n_head, seq_len = 64, 4, 6
    block_bidi = ModernTransformerBlock(d_model=d_model, n_head=n_head, causal=False)
    block_causal = ModernTransformerBlock(d_model=d_model, n_head=n_head, causal=True)

    # Share weights for exact comparability
    block_causal.load_state_dict(block_bidi.state_dict())

    x = torch.randn(1, seq_len, d_model)
    # Fixed permutation of sequence positions
    perm = torch.tensor([4, 0, 5, 2, 1, 3])
    x_perm = x[:, perm, :]

    # 1. Bidirectional Attention Equivariance Test
    # Block(pi(X)) must equal pi(Block(X))
    y_bidi = block_bidi(x)
    y_bidi_perm = block_bidi(x_perm)
    y_bidi_expected = y_bidi[:, perm, :]
    diff_bidi = (y_bidi_expected - y_bidi_perm).abs().max().item()
    print(f"Bidirectional permutation equivariance max diff: {diff_bidi:.3e}")
    learnkit.check(diff_bidi < 1e-6, f"Bidirectional block must be permutation-equivariant (< 1e-6), got {diff_bidi:.3e}")

    # 2. Causal Attention Order Leakage Test
    # Causal lower-triangular mask destroys permutation equivariance
    y_causal = block_causal(x)
    y_causal_perm = block_causal(x_perm)
    y_causal_expected = y_causal[:, perm, :]
    diff_causal = (y_causal_expected - y_causal_perm).abs().max().item()
    print(f"Causal block permutation divergence: {diff_causal:.3e}")
    learnkit.check(diff_causal > 0.1, f"Causal block must break equivariance (order leakage > 0.1), got {diff_causal:.3e}")

    # 3. Exact Block Parameter Count Verification
    # Expected formula for modern Llama-style block without biases:
    # Norms: 2 * d_model
    # Attention: W_q (d*d), W_k (d*kv), W_v (d*kv), W_o (d*d) -> 2*d^2 + 2*d*kv
    # SwiGLU: W_gate (d*d_ff), W_up (d*d_ff), W_down (d_ff*d) -> 3 * d * d_ff
    for d, h, h_kv, ff in [
        (64, 4, 4, 160),
        (128, 4, 2, 352),
        (576, 9, 3, 1536),  # SmolLM2-135M block configuration
    ]:
        block = ModernTransformerBlock(d_model=d, n_head=h, n_kv_head=h_kv, d_ff=ff)
        kv_dim = h_kv * (d // h)
        expected_params = (2 * d) + (2 * d * d + 2 * d * kv_dim) + (3 * d * ff)
        actual_params = sum(p.numel() for p in block.parameters())
        print(f"Block (d={d}, h={h}, kv={h_kv}, ff={ff}): Expected={expected_params:,} | Actual={actual_params:,}")
        learnkit.check(actual_params == expected_params, f"Block params ({actual_params}) must equal closed form ({expected_params})")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ Notebook 03 challenge solutions passed")
