"""Solution script for 15-fine-tuning-and-post-training / 03_lora_and_qlora_from_scratch.

Implements solutions for:
- Challenge 1: Principal Singular values and Singular vectors Adaptation (PiSSA) initialization.
- Challenge 2: Dynamic multi-tenant LoRA routing and activation scaling.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import torch  # noqa: E402


def pissa_svd_initialization(
    weight: torch.Tensor,
    rank: int,
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    """Initializes adapter matrices A and B using top-r SVD components (PiSSA).

    Returns:
    - W_residual: base weight minus top-r component
    - lora_A: (r, d_in)
    - lora_B: (d_out, r)
    """
    # SVD: W = U @ S @ Vh
    U, S, Vh = torch.linalg.svd(weight, full_matrices=False)

    # Extract top-r singular components
    Ur = U[:, :rank]
    Vhr = Vh[:rank, :]

    # B = Ur @ sqrt(Sr), A = sqrt(Sr) @ Vhr
    sqrt_S = torch.diag(torch.sqrt(S[:rank]))
    lora_B = Ur @ sqrt_S
    lora_A = sqrt_S @ Vhr

    # Residual matrix W_res = W - B @ A
    W_residual = weight - (lora_B @ lora_A)
    return W_residual, lora_A, lora_B


def multi_tenant_forward(
    x: torch.Tensor,
    base_weight: torch.Tensor,
    tenant_adapters: dict[str, tuple[torch.Tensor, torch.Tensor]],
    active_tenant: str,
    scaling: float = 2.0,
) -> torch.Tensor:
    """Computes dynamic multi-tenant inference without duplicating base model weights."""
    base_out = x @ base_weight.t()
    if active_tenant in tenant_adapters:
        A, B = tenant_adapters[active_tenant]
        lora_out = (x @ A.t()) @ B.t() * scaling
        return base_out + lora_out
    return base_out


def main() -> None:
    print("Executing 03_solutions.py...")
    torch.manual_seed(42)
    d_out, d_in, r = 64, 32, 4
    w_orig = torch.randn(d_out, d_in)

    w_res, a_pissa, b_pissa = pissa_svd_initialization(w_orig, r)
    w_reconstructed = w_res + (b_pissa @ a_pissa)

    max_svd_diff = torch.max(torch.abs(w_orig - w_reconstructed)).item()
    print(f"PiSSA Reconstructed Weight Discrepancy: {max_svd_diff:.2e}")
    assert torch.allclose(w_orig, w_reconstructed, atol=1e-5), "PiSSA decomposition must reconstruct exactly!"

    # Test multi-tenant forwarding
    x = torch.randn(5, d_in)
    tenants = {
        "tenant_finance": (torch.randn(r, d_in) * 0.01, torch.randn(d_out, r) * 0.01),
        "tenant_legal": (torch.randn(r, d_in) * 0.02, torch.randn(d_out, r) * 0.02),
    }

    out_base = multi_tenant_forward(x, w_orig, tenants, active_tenant="none")
    out_fin = multi_tenant_forward(x, w_orig, tenants, active_tenant="tenant_finance")
    out_leg = multi_tenant_forward(x, w_orig, tenants, active_tenant="tenant_legal")

    assert not torch.allclose(out_fin, out_base), "Tenant adaptation must perturb output!"
    assert not torch.allclose(out_fin, out_leg), "Different tenants must produce distinct outputs!"
    print("✓ Multi-tenant LoRA routing verified successfully.")

    fig, ax = plt.subplots(figsize=(5, 3))
    ax.bar(["PiSSA Discrepancy (x1e-6)"], [max_svd_diff * 1e6], color="#9467bd")
    ax.set_title("PiSSA SVD Round-Trip Precision")
    plt.tight_layout()
    plt.close(fig)
    print("✅ 03_solutions.py completed successfully.")


if __name__ == "__main__":
    main()
