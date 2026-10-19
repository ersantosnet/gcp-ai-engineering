#!/usr/bin/env python3
"""Solutions for Folder 15 (Fine-Tuning & Post-Training) — Notebook 04 Challenges.

Challenge 1: Dynamic Temperature Annealing in Knowledge Distillation
Challenge 2: DARE (Drop And REscale) Model Merging
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import torch  # noqa: E402
import torch.nn as nn  # noqa: E402
import torch.nn.functional as F  # noqa: E402

# ---------------------------------------------------------------------------
# Challenge 1: Dynamic Temperature Annealing in Knowledge Distillation
# ---------------------------------------------------------------------------

class SimpleMLP(nn.Module):
    """Simple 2-layer perceptron for testing distillation annealing."""

    def __init__(self, in_features: int, hidden_dim: int, out_classes: int) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_features, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, out_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


def annealed_temperature(epoch: int, total_epochs: int, t_start: float = 5.0, t_end: float = 1.0) -> float:
    """Cosine decay schedule for knowledge distillation temperature."""
    decay = 0.5 * (1.0 + torch.cos(torch.tensor(torch.pi * epoch / total_epochs)).item())
    return t_end + (t_start - t_end) * decay


def distillation_step(
    student: nn.Module,
    x: torch.Tensor,
    y: torch.Tensor,
    teacher_logits: torch.Tensor,
    temp: float,
    alpha: float = 0.7,
) -> torch.Tensor:
    """Single distillation loss step with temperature scaling and T^2 factor."""
    student_logits = student(x)
    loss_ce = F.cross_entropy(student_logits, y)
    loss_kl = F.kl_div(
        F.log_softmax(student_logits / temp, dim=-1),
        F.softmax(teacher_logits / temp, dim=-1),
        reduction="batchmean",
    ) * (temp * temp)
    return (1.0 - alpha) * loss_ce + alpha * loss_kl


def run_challenge_1() -> None:
    print("=== Challenge 1: Dynamic Temperature Annealing ===")
    torch.manual_seed(42)
    in_dim, n_classes = 8, 3
    x_train = torch.randn(100, in_dim)
    y_train = torch.randint(0, n_classes, (100,))

    teacher = SimpleMLP(in_dim, 32, n_classes)
    student = SimpleMLP(in_dim, 12, n_classes)
    opt = torch.optim.Adam(student.parameters(), lr=0.01)

    with torch.no_grad():
        t_logits = teacher(x_train)

    epochs = 10
    temps: list[float] = []
    losses: list[float] = []

    for ep in range(epochs):
        t = annealed_temperature(ep, epochs, t_start=5.0, t_end=1.0)
        temps.append(t)
        opt.zero_grad()
        loss = distillation_step(student, x_train, y_train, t_logits, temp=t)
        loss.backward()
        opt.step()
        losses.append(loss.item())

    print(f"Annealed T from {temps[0]:.2f} down to {temps[-1]:.2f}")
    print(f"Initial Loss: {losses[0]:.4f} -> Final Loss: {losses[-1]:.4f}")
    assert temps[0] > temps[-1], "Temperature should anneal downward!"
    assert losses[-1] < losses[0], "Loss should decrease over training!"


# ---------------------------------------------------------------------------
# Challenge 2: DARE (Drop And REscale) Model Merging
# ---------------------------------------------------------------------------

def dare_merge_tensor(
    deltas: list[torch.Tensor],
    drop_rate: float = 0.3,
    seed: int = 42,
) -> torch.Tensor:
    """DARE (Drop And REscale) sparsification and merging across task deltas.

    Each delta drops elements with probability drop_rate and rescales remaining by 1 / (1 - drop_rate).
    """
    g = torch.Generator()
    g.manual_seed(seed)

    rescaled_deltas: list[torch.Tensor] = []
    keep_prob = 1.0 - drop_rate

    for d in deltas:
        # Bernoulli mask of elements to keep
        keep_mask = (torch.rand(d.shape, generator=g) < keep_prob).float()
        # Sparsify and rescale
        d_dare = (d * keep_mask) / keep_prob
        rescaled_deltas.append(d_dare)

    # Average rescaled deltas
    stacked = torch.stack(rescaled_deltas, dim=0)
    return stacked.mean(dim=0)


def run_challenge_2() -> None:
    print("\n=== Challenge 2: DARE Model Merging ===")
    torch.manual_seed(101)
    base_param = torch.zeros(100)
    delta1 = torch.randn(100) * 0.5
    delta2 = torch.randn(100) * 0.5

    merged_delta = dare_merge_tensor([delta1, delta2], drop_rate=0.4)
    merged_param = base_param + merged_delta

    # Verify non-trivial delta magnitude and sparsity properties
    print(f"Original delta 1 norm: {delta1.norm().item():.3f}")
    print(f"Original delta 2 norm: {delta2.norm().item():.3f}")
    print(f"DARE Merged delta norm: {merged_delta.norm().item():.3f}")
    assert merged_param.shape == base_param.shape, "Merged parameter shape must match base!"
    assert merged_delta.norm() > 0.1, "Merged delta must retain signal!"


def main() -> None:
    run_challenge_1()
    run_challenge_2()

    # Optional plot validation for headless execution (Q13)
    fig, ax = plt.subplots(figsize=(5, 3))
    ax.plot(range(10), [annealed_temperature(e, 10) for e in range(10)], marker="o", color="#1a73e8")
    ax.set_title("Temperature Annealing Schedule")
    plt.tight_layout()
    plt.close(fig)
    print("\nAll Folder 15 / Notebook 04 challenge solutions verified successfully!")


if __name__ == "__main__":
    main()
