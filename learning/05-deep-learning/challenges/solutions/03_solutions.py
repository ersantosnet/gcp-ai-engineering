"""Folder 05 · Notebook 03 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 05-deep-learning/challenges/solutions/03_solutions.py

- Challenge 1 — From-scratch BatchNorm1d, LayerNorm, and RMSNorm:
  Implements the forward pass and analytical backward passes for BatchNorm1d, LayerNorm, and RMSNorm;
  verifies numerical parity against torch.nn implementations and autograd within atol=1e-6 in float64.
- Challenge 2 — 20-Layer Plain vs Pre-RMSNorm Residual MLP Gradient Flow:
  Demonstrates gradient vanishing in a 20-layer plain MLP with subcritical He initialization
  (input-to-output gradient norm ratio < 1e-3); demonstrates that Pre-RMSNorm residual connections
  restore stable, order O(1) gradient propagation across all 20 layers.
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)
import matplotlib

matplotlib.use("Agg")
import torch
import torch.nn as nn


class ScratchBatchNorm1d:
    """From-scratch BatchNorm1d with running statistics and analytical backward pass."""

    def __init__(self, num_features: int, eps: float = 1e-5, momentum: float = 0.1):
        self.num_features = num_features
        self.eps = eps
        self.momentum = momentum
        self.training = True
        self.running_mean = torch.zeros(num_features, dtype=torch.float64)
        self.running_var = torch.ones(num_features, dtype=torch.float64)

    def forward(self, x: torch.Tensor, gamma: torch.Tensor, beta: torch.Tensor) -> torch.Tensor:
        self.x = x
        self.gamma = gamma
        self.beta = beta
        if self.training:
            self.mean = x.mean(dim=0, keepdim=True)
            self.var = x.var(dim=0, keepdim=True, unbiased=False)
            self.inv_std = 1.0 / torch.sqrt(self.var + self.eps)
            self.x_hat = (x - self.mean) * self.inv_std
            # Update running stats (unbiased sample variance)
            n = x.shape[0]
            unbiased_var = self.var * (n / max(n - 1, 1))
            self.running_mean = (1.0 - self.momentum) * self.running_mean + self.momentum * self.mean.squeeze(0)
            self.running_var = (1.0 - self.momentum) * self.running_var + self.momentum * unbiased_var.squeeze(0)
        else:
            inv_std = 1.0 / torch.sqrt(self.running_var + self.eps)
            self.x_hat = (x - self.running_mean) * inv_std
        return self.x_hat * gamma + beta

    def backward(self, dy: torch.Tensor):
        dgamma = (dy * self.x_hat).sum(dim=0)
        dbeta = dy.sum(dim=0)
        dx_hat = dy * self.gamma
        dx = self.inv_std * (
            dx_hat
            - dx_hat.mean(dim=0, keepdim=True)
            - self.x_hat * (dx_hat * self.x_hat).mean(dim=0, keepdim=True)
        )
        return dx, dgamma, dbeta


class ScratchLayerNorm:
    """From-scratch LayerNorm with analytical backward pass."""

    def __init__(self, normalized_shape: int, eps: float = 1e-5):
        self.normalized_shape = normalized_shape
        self.eps = eps

    def forward(self, x: torch.Tensor, gamma: torch.Tensor, beta: torch.Tensor) -> torch.Tensor:
        self.x = x
        self.gamma = gamma
        self.beta = beta
        self.mean = x.mean(dim=-1, keepdim=True)
        self.var = x.var(dim=-1, keepdim=True, unbiased=False)
        self.inv_std = 1.0 / torch.sqrt(self.var + self.eps)
        self.x_hat = (x - self.mean) * self.inv_std
        return self.x_hat * gamma + beta

    def backward(self, dy: torch.Tensor):
        dgamma = (dy * self.x_hat).sum(dim=0)
        dbeta = dy.sum(dim=0)
        dx_hat = dy * self.gamma
        dx = self.inv_std * (
            dx_hat
            - dx_hat.mean(dim=-1, keepdim=True)
            - self.x_hat * (dx_hat * self.x_hat).mean(dim=-1, keepdim=True)
        )
        return dx, dgamma, dbeta


class ScratchRMSNorm:
    """From-scratch RMSNorm (Root Mean Square Layer Normalization) with analytical backward pass."""

    def __init__(self, normalized_shape: int, eps: float = 1e-5):
        self.normalized_shape = normalized_shape
        self.eps = eps

    def forward(self, x: torch.Tensor, gamma: torch.Tensor) -> torch.Tensor:
        self.x = x
        self.gamma = gamma
        self.rms = torch.sqrt(torch.mean(x**2, dim=-1, keepdim=True) + self.eps)
        self.x_hat = x / self.rms
        return self.x_hat * gamma

    def backward(self, dy: torch.Tensor):
        dgamma = (dy * self.x_hat).sum(dim=0)
        dx_hat = dy * self.gamma
        d = self.normalized_shape
        dx = (1.0 / self.rms) * (
            dx_hat - self.x_hat * (dx_hat * self.x_hat).sum(dim=-1, keepdim=True) / d
        )
        return dx, dgamma


def challenge_1() -> None:
    """Verify BatchNorm1d, LayerNorm, and RMSNorm against PyTorch modules and autograd."""
    print("=== Challenge 1: From-Scratch Normalization Parity & Analytical Backward ===")
    learnkit.seed_everything(42, deterministic=True)

    b_size, d_feat = 16, 32
    eps = 1e-5

    # 1. BatchNorm1d Parity
    x_bn = torch.randn(b_size, d_feat, dtype=torch.float64, requires_grad=True)
    gamma_bn = torch.randn(d_feat, dtype=torch.float64, requires_grad=True)
    beta_bn = torch.randn(d_feat, dtype=torch.float64, requires_grad=True)

    bn_scratch = ScratchBatchNorm1d(d_feat, eps=eps)
    out_scratch_bn = bn_scratch.forward(x_bn, gamma_bn, beta_bn)

    pt_bn = nn.BatchNorm1d(d_feat, eps=eps, dtype=torch.float64)
    with torch.no_grad():
        pt_bn.weight.copy_(gamma_bn)
        pt_bn.bias.copy_(beta_bn)
    out_pt_bn = pt_bn(x_bn)

    learnkit.assert_close(
        out_scratch_bn.detach().numpy(),
        out_pt_bn.detach().numpy(),
        atol=1e-6,
        name="Scratch BatchNorm1d forward output matches nn.BatchNorm1d",
    )

    loss_bn = (out_scratch_bn * 1.5).sum()
    loss_bn.backward()
    dy_bn = torch.full_like(out_scratch_bn, 1.5)
    dx_ana, dgamma_ana, dbeta_ana = bn_scratch.backward(dy_bn)

    learnkit.assert_close(
        x_bn.grad.numpy(),
        dx_ana.detach().numpy(),
        atol=1e-6,
        name="Scratch BatchNorm1d dx matches autograd",
    )
    learnkit.assert_close(
        gamma_bn.grad.numpy(),
        dgamma_ana.detach().numpy(),
        atol=1e-6,
        name="Scratch BatchNorm1d dgamma matches autograd",
    )
    learnkit.assert_close(
        beta_bn.grad.numpy(),
        dbeta_ana.detach().numpy(),
        atol=1e-6,
        name="Scratch BatchNorm1d dbeta matches autograd",
    )

    # 2. LayerNorm Parity
    x_ln = torch.randn(b_size, d_feat, dtype=torch.float64, requires_grad=True)
    gamma_ln = torch.randn(d_feat, dtype=torch.float64, requires_grad=True)
    beta_ln = torch.randn(d_feat, dtype=torch.float64, requires_grad=True)

    ln_scratch = ScratchLayerNorm(d_feat, eps=eps)
    out_scratch_ln = ln_scratch.forward(x_ln, gamma_ln, beta_ln)

    pt_ln = nn.LayerNorm(d_feat, eps=eps, dtype=torch.float64)
    with torch.no_grad():
        pt_ln.weight.copy_(gamma_ln)
        pt_ln.bias.copy_(beta_ln)
    out_pt_ln = pt_ln(x_ln)

    learnkit.assert_close(
        out_scratch_ln.detach().numpy(),
        out_pt_ln.detach().numpy(),
        atol=1e-6,
        name="Scratch LayerNorm forward output matches nn.LayerNorm",
    )

    loss_ln = (out_scratch_ln * 1.5).sum()
    loss_ln.backward()
    dy_ln = torch.full_like(out_scratch_ln, 1.5)
    dx_ln_ana, dgamma_ln_ana, dbeta_ln_ana = ln_scratch.backward(dy_ln)

    learnkit.assert_close(
        x_ln.grad.numpy(),
        dx_ln_ana.detach().numpy(),
        atol=1e-6,
        name="Scratch LayerNorm dx matches autograd",
    )
    learnkit.assert_close(
        gamma_ln.grad.numpy(),
        dgamma_ln_ana.detach().numpy(),
        atol=1e-6,
        name="Scratch LayerNorm dgamma matches autograd",
    )
    learnkit.assert_close(
        beta_ln.grad.numpy(),
        dbeta_ln_ana.detach().numpy(),
        atol=1e-6,
        name="Scratch LayerNorm dbeta matches autograd",
    )

    # 3. RMSNorm Parity
    x_rms = torch.randn(b_size, d_feat, dtype=torch.float64, requires_grad=True)
    gamma_rms = torch.randn(d_feat, dtype=torch.float64, requires_grad=True)

    rms_scratch = ScratchRMSNorm(d_feat, eps=eps)
    out_scratch_rms = rms_scratch.forward(x_rms, gamma_rms)

    pt_rms = nn.RMSNorm(d_feat, eps=eps, dtype=torch.float64)
    with torch.no_grad():
        pt_rms.weight.copy_(gamma_rms)
    out_pt_rms = pt_rms(x_rms)

    learnkit.assert_close(
        out_scratch_rms.detach().numpy(),
        out_pt_rms.detach().numpy(),
        atol=1e-6,
        name="Scratch RMSNorm forward output matches nn.RMSNorm",
    )

    loss_rms = (out_scratch_rms * 1.5).sum()
    loss_rms.backward()
    dy_rms = torch.full_like(out_scratch_rms, 1.5)
    dx_rms_ana, dgamma_rms_ana = rms_scratch.backward(dy_rms)

    learnkit.assert_close(
        x_rms.grad.numpy(),
        dx_rms_ana.detach().numpy(),
        atol=1e-6,
        name="Scratch RMSNorm dx matches autograd",
    )
    learnkit.assert_close(
        gamma_rms.grad.numpy(),
        dgamma_rms_ana.detach().numpy(),
        atol=1e-6,
        name="Scratch RMSNorm dgamma matches autograd",
    )
    print("  -> All 3 normalizations and analytical backward passes match PyTorch within atol=1e-6.")


def challenge_2() -> None:
    """Analyze gradient flow in 20-layer Plain vs Pre-RMSNorm Residual MLP with He initialization."""
    print("=== Challenge 2: 20-Layer Plain vs Pre-RMSNorm Residual Gradient Flow ===")
    learnkit.seed_everything(42, deterministic=True)

    depth = 20
    width = 64
    batch_size = 32

    # 1. Plain 20-Layer MLP with Subcritical He Init (Demonstrates Vanishing Gradient)
    layers = []
    for _ in range(depth):
        lin = nn.Linear(width, width, dtype=torch.float64)
        nn.init.kaiming_normal_(lin.weight, nonlinearity="relu")
        lin.weight.data *= 0.65  # sub-critical scaling factor
        nn.init.zeros_(lin.bias)
        layers.append(lin)
        layers.append(nn.ReLU())

    plain_net = nn.Sequential(*layers)
    x_plain = torch.randn(batch_size, width, dtype=torch.float64, requires_grad=True)
    out_plain = plain_net(x_plain)
    loss_plain = out_plain.sum()
    loss_plain.backward()

    g_in_plain = x_plain.grad.norm().item()
    g_out_plain = torch.ones_like(out_plain).norm().item()
    ratio_plain = g_in_plain / g_out_plain

    print(f"  Plain 20-layer MLP: input grad norm={g_in_plain:.2e}, output grad norm={g_out_plain:.2e}, ratio={ratio_plain:.2e}")
    learnkit.check(
        ratio_plain < 1e-3,
        f"Plain 20-layer MLP experiences severe gradient vanishing (ratio {ratio_plain:.2e} < 1e-3)",
    )

    # 2. Pre-RMSNorm Residual 20-Layer MLP
    class PreRMSNormResidualMLP(nn.Module):
        def __init__(self, depth: int, width: int):
            super().__init__()
            self.blocks = nn.ModuleList([
                nn.Sequential(
                    nn.RMSNorm(width, dtype=torch.float64),
                    nn.Linear(width, width, dtype=torch.float64),
                    nn.ReLU(),
                )
                for _ in range(depth)
            ])
            for b in self.blocks:
                nn.init.kaiming_normal_(b[1].weight, nonlinearity="relu")
                b[1].weight.data *= 0.65
                nn.init.zeros_(b[1].bias)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            h = x
            for block in self.blocks:
                h = h + block(h)
            return h

    res_net = PreRMSNormResidualMLP(depth=depth, width=width)
    x_res = torch.randn(batch_size, width, dtype=torch.float64, requires_grad=True)
    out_res = res_net(x_res)
    loss_res = out_res.sum()
    loss_res.backward()

    g_in_res = x_res.grad.norm().item()
    g_out_res = torch.ones_like(out_res).norm().item()
    ratio_res = g_in_res / g_out_res

    print(f"  Pre-RMSNorm Residual MLP: input grad norm={g_in_res:.2e}, output grad norm={g_out_res:.2e}, ratio={ratio_res:.2e}")
    learnkit.check(
        0.5 <= ratio_res <= 5.0,
        f"Pre-RMSNorm Residual MLP maintains healthy, order O(1) gradient flow (ratio={ratio_res:.2f})",
    )
    print("  -> Residual connections and Pre-RMSNorm prevent vanishing gradients across deep stacks.")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ 03_solutions.py passed all tests")
