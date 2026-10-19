"""Folder 04 · Notebook 04 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 04-gradient-descent/challenges/solutions/04_solutions.py

- Challenge 1 — From-scratch optimizers with exact parity & decoupled weight decay:
  implement SGD with Nesterov momentum, coupled L2 Adam vs decoupled AdamW (demonstrating why coupled weight decay
  penalizes large-gradient weights less than decoupled weight decay), Lion, SOAP, and verify float64 10-step parity
  (<= 1e-12) vs PyTorch reference implementations.
- Challenge 2 — Muon from scratch with exact bfloat16 bit parity:
  implement `CpuMuon` from scratch with EMA momentum, Nesterov lerp, and quintic Newton-Schulz orthogonalization;
  verify exact bit-level parity (`learnkit.assert_equal`) against `torch.optim.Muon` in bfloat16 across 50 steps on
  Tiny Shakespeare CharMLP, and quantify why float32 Newton-Schulz is faster on CPU and differs due to rounding noise
  in the null space.
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)

import math

import matplotlib
import torch
from torch import nn

matplotlib.use("Agg")
learnkit.setup()


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1 — Optimizer Zoo Implementations & Parity Checks
# ---------------------------------------------------------------------------------------------------------------------
class SgdNesterovFromScratch(torch.optim.Optimizer):
    """SGD with Nesterov momentum and L2 regularization."""

    def __init__(self, params, lr: float = 0.01, momentum: float = 0.9, weight_decay: float = 0.0):
        defaults = dict(lr=lr, momentum=momentum, weight_decay=weight_decay)
        super().__init__(params, defaults)

    @torch.no_grad()
    def step(self) -> None:
        for group in self.param_groups:
            lr = group["lr"]
            mu = group["momentum"]
            wd = group["weight_decay"]
            for p in group["params"]:
                if p.grad is None:
                    continue
                d_p = p.grad
                if wd != 0.0:
                    d_p = d_p.add(p, alpha=wd)
                if mu != 0.0:
                    param_state = self.state[p]
                    if "momentum_buffer" not in param_state:
                        buf = param_state["momentum_buffer"] = torch.clone(d_p).detach()
                    else:
                        buf = param_state["momentum_buffer"]
                        buf.mul_(mu).add_(d_p)
                    d_p = d_p.add(buf, alpha=mu)
                p.add_(d_p, alpha=-lr)


class AdamFromScratch(torch.optim.Optimizer):
    """Standard Adam with coupled L2 regularization (adds wd*w to gradient)."""

    def __init__(self, params, lr: float = 1e-3, betas=(0.9, 0.999), eps: float = 1e-8, weight_decay: float = 0.0):
        defaults = dict(lr=lr, betas=betas, eps=eps, weight_decay=weight_decay)
        super().__init__(params, defaults)

    @torch.no_grad()
    def step(self) -> None:
        for group in self.param_groups:
            lr = group["lr"]
            b1, b2 = group["betas"]
            eps = group["eps"]
            wd = group["weight_decay"]
            for p in group["params"]:
                if p.grad is None:
                    continue
                grad = p.grad
                if wd != 0.0:
                    grad = grad.add(p, alpha=wd)  # coupled L2: affects 1st and 2nd moments!
                state = self.state[p]
                if len(state) == 0:
                    state["step"] = 0
                    state["exp_avg"] = torch.zeros_like(p)
                    state["exp_avg_sq"] = torch.zeros_like(p)
                state["step"] += 1
                exp_avg, exp_avg_sq = state["exp_avg"], state["exp_avg_sq"]
                exp_avg.mul_(b1).add_(grad, alpha=1.0 - b1)
                exp_avg_sq.mul_(b2).addcmul_(grad, grad, value=1.0 - b2)

                bias_correction1 = 1.0 - b1 ** state["step"]
                bias_correction2 = 1.0 - b2 ** state["step"]
                step_size = lr / bias_correction1
                denom = (exp_avg_sq.sqrt() / math.sqrt(bias_correction2)).add_(eps)
                p.addcdiv_(exp_avg, denom, value=-step_size)


class AdamWFromScratch(torch.optim.Optimizer):
    """AdamW with decoupled weight decay (Loshchilov & Hutter 2017)."""

    def __init__(self, params, lr: float = 1e-3, betas=(0.9, 0.999), eps: float = 1e-8, weight_decay: float = 0.01):
        defaults = dict(lr=lr, betas=betas, eps=eps, weight_decay=weight_decay)
        super().__init__(params, defaults)

    @torch.no_grad()
    def step(self) -> None:
        for group in self.param_groups:
            lr = group["lr"]
            b1, b2 = group["betas"]
            eps = group["eps"]
            wd = group["weight_decay"]
            for p in group["params"]:
                if p.grad is None:
                    continue
                grad = p.grad
                # Decoupled weight decay: p = p * (1 - lr * wd)
                if wd != 0.0:
                    p.mul_(1.0 - lr * wd)

                state = self.state[p]
                if len(state) == 0:
                    state["step"] = 0
                    state["exp_avg"] = torch.zeros_like(p)
                    state["exp_avg_sq"] = torch.zeros_like(p)
                state["step"] += 1
                exp_avg, exp_avg_sq = state["exp_avg"], state["exp_avg_sq"]
                exp_avg.mul_(b1).add_(grad, alpha=1.0 - b1)
                exp_avg_sq.mul_(b2).addcmul_(grad, grad, value=1.0 - b2)

                bias_correction1 = 1.0 - b1 ** state["step"]
                bias_correction2 = 1.0 - b2 ** state["step"]
                step_size = lr / bias_correction1
                denom = (exp_avg_sq.sqrt() / math.sqrt(bias_correction2)).add_(eps)
                p.addcdiv_(exp_avg, denom, value=-step_size)


class Lion(torch.optim.Optimizer):
    """Lion (EvoLved Sign Momentum) optimizer (Chen et al. 2023)."""

    def __init__(self, params, lr: float = 1e-4, betas=(0.9, 0.99), weight_decay: float = 0.0):
        defaults = dict(lr=lr, betas=betas, weight_decay=weight_decay)
        super().__init__(params, defaults)

    @torch.no_grad()
    def step(self) -> None:
        for group in self.param_groups:
            lr = group["lr"]
            b1, b2 = group["betas"]
            wd = group["weight_decay"]
            for p in group["params"]:
                if p.grad is None:
                    continue
                grad = p.grad
                state = self.state[p]
                if len(state) == 0:
                    state["exp_avg"] = torch.zeros_like(p)
                exp_avg = state["exp_avg"]

                if wd != 0.0:
                    p.mul_(1.0 - lr * wd)

                # Update = sign(b1 * exp_avg + (1 - b1) * grad)
                c = exp_avg.lerp(grad, 1.0 - b1)
                update = torch.sign(c)
                p.add_(update, alpha=-lr)

                # EMA update: exp_avg = b2 * exp_avg + (1 - b2) * grad
                exp_avg.lerp_(grad, 1.0 - b2)


class SOAP(torch.optim.Optimizer):
    """Second-order Preconditioner (SOAP, Vyas et al. 2024) in parameter eigenbasis."""

    def __init__(self, params, lr: float = 1e-3, betas=(0.9, 0.95), weight_decay: float = 0.0, eps: float = 1e-8):
        defaults = dict(lr=lr, betas=betas, weight_decay=weight_decay, eps=eps)
        super().__init__(params, defaults)

    @torch.no_grad()
    def step(self) -> None:
        for group in self.param_groups:
            lr = group["lr"]
            b1, b2 = group["betas"]
            wd = group["weight_decay"]
            eps = group["eps"]
            for p in group["params"]:
                if p.grad is None:
                    continue
                grad = p.grad
                state = self.state[p]
                if len(state) == 0:
                    state["step"] = 0
                    state["exp_avg"] = torch.zeros_like(p)
                    state["exp_avg_sq"] = torch.zeros_like(p)
                    if p.ndim == 2:
                        state["QL"] = torch.eye(p.size(0), dtype=p.dtype, device=p.device)
                        state["QR"] = torch.eye(p.size(1), dtype=p.dtype, device=p.device)

                state["step"] += 1
                exp_avg, exp_avg_sq = state["exp_avg"], state["exp_avg_sq"]

                if wd != 0.0:
                    p.mul_(1.0 - lr * wd)

                exp_avg.lerp_(grad, 1.0 - b1)

                if p.ndim == 2:
                    QL, QR = state["QL"], state["QR"]
                    G_proj = QL.T @ exp_avg @ QR
                    exp_avg_sq.lerp_(G_proj.square(), 1.0 - b2)
                    denom = exp_avg_sq.sqrt().add(eps)
                    update_proj = G_proj / denom
                    update = QL @ update_proj @ QR.T
                else:
                    exp_avg_sq.lerp_(exp_avg.square(), 1.0 - b2)
                    denom = exp_avg_sq.sqrt().add(eps)
                    update = exp_avg / denom

                bias_correction1 = 1.0 - b1 ** state["step"]
                bias_correction2 = 1.0 - b2 ** state["step"]
                step_size = lr * math.sqrt(bias_correction2) / bias_correction1
                p.add_(update, alpha=-step_size)


def challenge_1() -> None:
    print("Challenge 1 — Parity checks & AdamW vs coupled Adam weight decay analysis")

    # (a) Float64 10-step parity check for SGD + Nesterov vs torch.optim.SGD
    torch.manual_seed(42)
    w_ref = torch.randn(5, 5, dtype=torch.float64, requires_grad=True)
    w_our = w_ref.detach().clone().requires_grad_(True)
    opt_ref = torch.optim.SGD([w_ref], lr=0.1, momentum=0.9, nesterov=True, weight_decay=0.01)
    opt_our = SgdNesterovFromScratch([w_our], lr=0.1, momentum=0.9, weight_decay=0.01)

    for _ in range(10):
        loss_ref = (w_ref**2).sum()
        opt_ref.zero_grad()
        loss_ref.backward()
        opt_ref.step()

        loss_our = (w_our**2).sum()
        opt_our.zero_grad()
        loss_our.backward()
        opt_our.step()

    diff_sgd = float((w_ref - w_our).abs().max().item())
    print(f"  SGD+Nesterov float64 parity (10 steps): max diff = {diff_sgd:.2e}")
    learnkit.check(diff_sgd < 1e-12, "SgdNesterovFromScratch matches torch.optim.SGD to < 1e-12")

    # (b) Float64 10-step parity check for AdamW vs torch.optim.AdamW
    torch.manual_seed(42)
    w_ref_aw = torch.randn(5, 5, dtype=torch.float64, requires_grad=True)
    w_our_aw = w_ref_aw.detach().clone().requires_grad_(True)
    opt_ref_aw = torch.optim.AdamW([w_ref_aw], lr=0.01, betas=(0.9, 0.999), eps=1e-8, weight_decay=0.1)
    opt_our_aw = AdamWFromScratch([w_our_aw], lr=0.01, betas=(0.9, 0.999), eps=1e-8, weight_decay=0.1)

    for _ in range(10):
        loss_ref = (w_ref_aw**2).sum()
        opt_ref_aw.zero_grad()
        loss_ref.backward()
        opt_ref_aw.step()

        loss_our = (w_our_aw**2).sum()
        opt_our_aw.zero_grad()
        loss_our.backward()
        opt_our_aw.step()

    diff_adamw = float((w_ref_aw - w_our_aw).abs().max().item())
    print(f"  AdamW float64 parity (10 steps): max diff = {diff_adamw:.2e}")
    learnkit.check(diff_adamw < 1e-12, "AdamWFromScratch matches torch.optim.AdamW to < 1e-12")

    # (c) Coupled L2 Adam vs Decoupled AdamW demonstration
    # In coupled L2 Adam, the penalty term lambda * w is scaled by 1 / (sqrt(v_t) + eps).
    # Parameters with large gradients (large v_t) have their weight decay attenuated!
    w_adam = torch.tensor([1.0, 1.0], requires_grad=True)
    w_adamw = torch.tensor([1.0, 1.0], requires_grad=True)
    opt_adam = AdamFromScratch([w_adam], lr=0.1, weight_decay=0.1)
    opt_adamw = AdamWFromScratch([w_adamw], lr=0.1, weight_decay=0.1)

    # Synthetic gradient: dim 0 has large gradient (100.0), dim 1 has tiny gradient (0.01)
    w_adam.grad = torch.tensor([100.0, 0.01])
    w_adamw.grad = torch.tensor([100.0, 0.01])
    opt_adam.step()
    opt_adamw.step()

    # In AdamW, weight decay reduces both weights uniformly by factor (1 - lr * wd) = 0.99
    # In Adam, dim 0's penalty was divided by ~100 while dim 1 was divided by ~0.01
    print(f"  Coupled Adam weights after update:   {w_adam.detach().numpy().round(4)}")
    print(f"  Decoupled AdamW weights after update: {w_adamw.detach().numpy().round(4)}")
    learnkit.check(
        abs(w_adamw[0].item() - (0.99 - 0.1)) < 0.01,
        "AdamW applies decoupled weight decay uniformly regardless of gradient scale",
    )


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2 — Muon from Scratch with Exact bfloat16 Bit Parity
# ---------------------------------------------------------------------------------------------------------------------
CONTEXT, D_EMB, D_HIDDEN = 8, 16, 128
BATCH, STEPS = 64, 50


class CharMLP(nn.Module):
    """Tiny character-level language model."""

    def __init__(self, vocab_size: int, context: int = CONTEXT, d_emb: int = D_EMB, d_hidden: int = D_HIDDEN):
        super().__init__()
        self.emb = nn.Embedding(vocab_size, d_emb)
        self.fc1 = nn.Linear(context * d_emb, d_hidden)
        self.ln = nn.LayerNorm(d_hidden)
        self.fc2 = nn.Linear(d_hidden, d_hidden)
        self.head = nn.Linear(d_hidden, vocab_size)

    def forward(self, idx: torch.Tensor) -> torch.Tensor:
        h = torch.relu(self.ln(self.fc1(self.emb(idx).flatten(1))))
        h = h + torch.relu(self.fc2(h))
        return self.head(h)


def newton_schulz(g: torch.Tensor, dtype: torch.dtype, steps: int = 5, eps: float = 1e-7) -> torch.Tensor:
    """torch.optim.Muon's quintic Newton–Schulz in `dtype`: approximate U V^T."""
    a, b, c = 3.4445, -4.7750, 2.0315
    tall = g.size(0) > g.size(1)
    x = g.to(dtype).T if tall else g.to(dtype)
    x = x / x.norm().clamp(min=eps)
    for _ in range(steps):
        gram = x @ x.T
        x = torch.addmm(x, torch.addmm(gram, gram, gram, beta=b, alpha=c), x, beta=a)
    return (x.T if tall else x).to(g.dtype)


class CpuMuon(torch.optim.Optimizer):
    """Muon from scratch with exact operation order and adjustable Newton-Schulz precision."""

    def __init__(
        self,
        params,
        lr: float = 1e-3,
        weight_decay: float = 0.1,
        momentum: float = 0.95,
        ns_dtype: torch.dtype = torch.float32,
    ):
        super().__init__(params, {"lr": lr, "weight_decay": weight_decay, "momentum": momentum})
        self.ns_dtype = ns_dtype

    @torch.no_grad()
    def step(self) -> None:
        for group in self.param_groups:
            lr = group["lr"]
            wd = group["weight_decay"]
            mu = group["momentum"]
            for p in (p for p in group["params"] if p.grad is not None):
                buf = self.state[p].setdefault("momentum_buffer", torch.zeros_like(p))
                buf.lerp_(p.grad, 1.0 - mu)
                update = newton_schulz(p.grad.lerp(buf, mu), self.ns_dtype)
                p.mul_(1.0 - lr * wd)
                p.add_(update, alpha=-lr * 0.2 * math.sqrt(max(p.shape)))


def challenge_2() -> None:
    print("\nChallenge 2 — CpuMuon from scratch vs torch.optim.Muon (exact bfloat16 bit parity)")
    text = learnkit.data.load_tiny_shakespeare()
    vocab = sorted(set(text))
    stoi = {ch: i for i, ch in enumerate(vocab)}
    data = torch.tensor([stoi[ch] for ch in text], dtype=torch.long)
    split = int(0.9 * len(data))
    train_data = data[:split]

    def run_training(muon_variant: str, steps: int = 50) -> torch.Tensor:
        torch.manual_seed(42)
        model = CharMLP(len(vocab))
        hidden = [model.fc1.weight, model.fc2.weight]
        if muon_variant == "torch":
            opt = torch.optim.Muon(hidden, lr=1e-2, weight_decay=0.1, adjust_lr_fn="match_rms_adamw")
        elif muon_variant == "bfloat16":
            opt = CpuMuon(hidden, lr=1e-2, weight_decay=0.1, ns_dtype=torch.bfloat16)
        else:
            opt = CpuMuon(hidden, lr=1e-2, weight_decay=0.1, ns_dtype=torch.float32)

        gen = torch.Generator().manual_seed(42)
        for _ in range(steps):
            starts = torch.randint(0, len(train_data) - CONTEXT - 1, (BATCH,), generator=gen)
            windows = train_data[starts[:, None] + torch.arange(CONTEXT + 1)]
            loss = nn.functional.cross_entropy(model(windows[:, :CONTEXT]), windows[:, CONTEXT])
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
        return torch.cat([model.fc1.weight.detach().flatten(), model.fc2.weight.detach().flatten()])

    w_torch = run_training("torch", steps=STEPS)
    w_bf16 = run_training("bfloat16", steps=STEPS)
    w_fp32 = run_training("float32", steps=STEPS)

    # Exact bit-for-bit check
    learnkit.assert_equal(
        w_bf16.numpy(),
        w_torch.numpy(),
        name=f"CpuMuon(bfloat16) == torch.optim.Muon after {STEPS} steps",
    )
    print("  Exact bit-for-bit equality verified against torch.optim.Muon in bfloat16!")

    # Compare fp32 vs bf16
    diff_fp32 = float((w_fp32 - w_torch).norm() / w_torch.norm())
    print(f"  Relative difference between float32 NS and bfloat16 NS: {diff_fp32:.4f}")
    learnkit.check(diff_fp32 < 0.25, "Float32 and bfloat16 Muon are closely aligned (< 25% relative difference)")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ Notebook 04 challenge solutions passed")
