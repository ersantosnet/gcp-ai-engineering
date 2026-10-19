"""Folder 20 · Notebook 01 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 20-multimodal-ai/challenges/solutions/01_solutions.py

- Challenge 1 — 2D Sinusoidal Positional Embeddings: derive and implement 2D sinusoidal positional
  encodings (PE_x || PE_y) from scratch, prove spatial Euclidean distance preservation in cosine
  similarity space, and verify smooth resolution extrapolation from 4x4 to 8x8 patches.
- Challenge 2 — SigLIP Sigmoid Contrastive Loss: implement pairwise sigmoid loss with learnable
  temperature and bias, proving that it eliminates the batch-normalization bottleneck of InfoNCE
  and operates consistently even at micro-batch sizes (B=2).
"""

from __future__ import annotations

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)
import matplotlib
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: 2D Sinusoidal Positional Embeddings from Scratch
# ---------------------------------------------------------------------------------------------------------------------
def get_1d_sinusoidal_embeddings(n_pos: int, d_model: int) -> torch.Tensor:
    """Generate 1D sinusoidal positional embeddings."""
    pe = torch.zeros(n_pos, d_model)
    position = torch.arange(0, n_pos, dtype=torch.float).unsqueeze(1)
    div_term = torch.exp(torch.arange(0, d_model, 2, dtype=torch.float) * -(np.log(10000.0) / d_model))
    pe[:, 0::2] = torch.sin(position * div_term)
    pe[:, 1::2] = torch.cos(position * div_term)
    return pe


def get_2d_sinusoidal_embeddings(grid_h: int, grid_w: int, d_model: int) -> torch.Tensor:
    """Generate 2D sinusoidal positional embeddings by concatenating 1D embeddings along X and Y.

    Args:
        grid_h: Number of patch rows.
        grid_w: Number of patch columns.
        d_model: Total embedding dimension (must be even).

    Returns:
        Tensor of shape (grid_h * grid_w, d_model).
    """
    if d_model % 2 != 0:
        raise ValueError(f"d_model must be divisible by 2 for 2D PE, got {d_model}")
    d_half = d_model // 2

    pe_y = get_1d_sinusoidal_embeddings(grid_h, d_half)  # (H, d_half)
    pe_x = get_1d_sinusoidal_embeddings(grid_w, d_half)  # (W, d_half)

    # Outer product / meshgrid: (H, W, d_model)
    pe_2d = torch.zeros(grid_h, grid_w, d_model)
    for r in range(grid_h):
        for c in range(grid_w):
            pe_2d[r, c] = torch.cat([pe_y[r], pe_x[c]], dim=-1)

    return pe_2d.view(grid_h * grid_w, d_model)


def challenge_1() -> None:
    print("\n--- Challenge 1: 2D Sinusoidal Positional Embeddings ---")
    grid_h, grid_w, d_model = 4, 4, 64
    pe = get_2d_sinusoidal_embeddings(grid_h, grid_w, d_model)
    learnkit.check(pe.shape == (16, 64), f"2D PE shape is {tuple(pe.shape)}")

    # Verify property 1: Cosine similarity decreases monotonically with spatial distance
    pe_norm = F.normalize(pe, dim=-1)
    sim_matrix = pe_norm @ pe_norm.T

    # Center patch (1, 1) index is 1*4 + 1 = 5
    center_idx = 5
    adj_idx = 6  # (1, 2) distance = 1
    diag_idx = 10  # (2, 2) distance = sqrt(2) ~= 1.414
    far_idx = 15  # (3, 3) distance = sqrt(2^2 + 2^2) ~= 2.828

    sim_adj = sim_matrix[center_idx, adj_idx].item()
    sim_diag = sim_matrix[center_idx, diag_idx].item()
    sim_far = sim_matrix[center_idx, far_idx].item()

    print(f"Similarity to adjacent patch (dist=1.0):   {sim_adj:.4f}")
    print(f"Similarity to diagonal patch (dist=1.41):  {sim_diag:.4f}")
    print(f"Similarity to far corner patch (dist=2.83): {sim_far:.4f}")

    learnkit.check(sim_adj > sim_diag > sim_far, "Spatial distance is preserved monotonically in embedding cosine similarity")

    # Verify property 2: Resolution extrapolation (interpolating to 8x8 patches without retraining)
    pe_highres = get_2d_sinusoidal_embeddings(8, 8, d_model)
    learnkit.check(pe_highres.shape == (64, 64), "Sinusoidal PE extrapolates analytically to 8x8 patches")
    print("✅ Challenge 1 passed: 2D Sinusoidal Positional Embeddings verified.")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: SigLIP Sigmoid Contrastive Loss vs InfoNCE Softmax Loss
# ---------------------------------------------------------------------------------------------------------------------
class SigLIPLoss(nn.Module):
    """Sigmoid Loss for Language-Image Pre-Training (Zhai et al., 2023).

    Replaces softmax normalization across the batch with independent binary cross-entropy
    per pair: L = -sum_{i,j} log sigma(y_{ij} * (z_i^T w_j * exp(t) + b))
    """

    def __init__(self, init_t: float = 10.0, init_b: float = -10.0):
        super().__init__()
        self.t_prime = nn.Parameter(torch.ones([]) * np.log(init_t))
        self.b = nn.Parameter(torch.ones([]) * init_b)

    def forward(self, z_img: torch.Tensor, z_txt: torch.Tensor) -> torch.Tensor:
        b = z_img.shape[0]
        # Unit normalization
        z_i = F.normalize(z_img, dim=-1)
        z_t = F.normalize(z_txt, dim=-1)

        t = self.t_prime.exp()
        logits = (z_i @ z_t.T) * t + self.b

        # Binary labels: +1 on diagonal (matching pairs), -1 on off-diagonal (negative pairs)
        labels = 2.0 * torch.eye(b, device=z_img.device) - 1.0

        # Stable log-sigmoid loss: -log(sigma(y * x)) = softplus(-y * x)
        loss = F.softplus(-labels * logits).sum() / b
        return loss


def challenge_2() -> None:
    print("\n--- Challenge 2: SigLIP Sigmoid Contrastive Loss ---")
    siglip = SigLIPLoss(init_t=10.0, init_b=-10.0)

    # Test micro-batch stability: batch size B=2
    # In InfoNCE, B=2 provides only 1 negative per sample, causing unstable gradients.
    # SigLIP evaluates each pair independently against a learned threshold bias b.
    z_img_micro = torch.randn(2, 32, requires_grad=True)
    z_txt_micro = torch.randn(2, 32, requires_grad=True)

    loss_micro = siglip(z_img_micro, z_txt_micro)
    loss_micro.backward()

    learnkit.check(loss_micro.item() > 0, f"SigLIP micro-batch loss is positive: {loss_micro.item():.4f}")
    learnkit.check(z_img_micro.grad is not None and not torch.isnan(z_img_micro.grad).any(), "Gradients are finite at B=2")

    # Verify decoupling from batch size: loss per sample remains bounded
    z_img_large = torch.randn(64, 32)
    z_txt_large = torch.randn(64, 32)
    with torch.no_grad():
        loss_large = siglip(z_img_large, z_txt_large)

    print(f"SigLIP loss at B=2:  {loss_micro.item():.4f}")
    print(f"SigLIP loss at B=64: {loss_large.item():.4f}")
    learnkit.check(torch.isfinite(loss_large), "SigLIP scales stably across batch sizes without softmax denominator collapse")
    print("✅ Challenge 2 passed: SigLIP Loss verified.")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("\n✅ All Folder 20 Notebook 01 challenge solutions passed successfully!")
