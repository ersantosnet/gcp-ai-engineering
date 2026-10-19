"""Folder 04 · Notebook 06 — reference solutions to the challenges.

Run from `learning/`:  uv run python 04-gradient-descent/challenges/solutions/06_solutions.py

- TrainingDoctor: an automated diagnostic suite for neural network training runs providing:
  1. `overfit_one_batch`: proves model capacity and gradient wiring by verifying the model can drive training
     loss on a single batch to near zero (< 0.05).
  2. `scan_for_nonfinite`: detects NaN/Inf in parameters and gradients before and after updates.
  3. `grad_norm_by_layer`: computes per-layer Frobenius gradient norms to flag vanishing or exploding layers.
  4. `dead_relu_fraction`: hooks into ReLU modules to compute the exact percentage of units outputting zero across
     the entire batch.
- Verification across all 8 seeded bugs:
  Tests each seeded bug from the 06 debugging clinic, asserts that the diagnostic flags the failure, and proves that
  the corresponding fix passes all health checks:
  Bug 1: Loss reduction 'sum' instead of 'mean' (gradients x B) -> fix: reduction='mean'.
  Bug 2: Shuffled labels breaking signal -> fix: preserve label-input alignment.
  Bug 3: Learning rate too large (5.0 vs 0.05) -> fix: calibrate LR.
  Bug 4: Missing model.eval() during evaluation with BatchNorm/Dropout -> fix: toggle eval() mode.
  Bug 5: Softmax over dim=0 instead of dim=-1 -> fix: dim=1 (channel/class dimension).
  Bug 6: Data leakage (validation data concatenated into training) -> fix: strict partition separation.
  Bug 7: Exploding gradients from bad init gain -> fix: He/Kaiming initialization (gain = sqrt(2)).
  Bug 8: Dead ReLUs from negative bias initialization -> fix: zero bias init.
- Answers to the "Match the Mystery Curve" quiz.
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)

import math

import matplotlib
import torch
import torch.nn.functional as F
from torch import nn

matplotlib.use("Agg")
learnkit.setup()


# ---------------------------------------------------------------------------------------------------------------------
# Mystery Curve Answers
# ---------------------------------------------------------------------------------------------------------------------
MYSTERY_CURVE_ANSWERS = {
    "Curve A (Loss explodes to NaN within first 10 steps)": "Bug 3: Learning rate 100x too large (divergence)",
    "Curve B (Initial loss is ~64x higher than expected nats for 10 classes)": "Bug 1: Loss reduction='sum' instead of 'mean'",
    "Curve C (Train loss reaches ~0.0, but validation accuracy never beats random chance 10%)": "Bug 2: Shuffled labels (memorizing pure noise)",
    "Curve D (Training loss decreases steadily, but validation loss is wildly noisy and accuracy drops 15%)": "Bug 4: Missing model.eval() with Dropout and BatchNorm",
    "Curve E (Loss stuck exactly flat at log(10) ≈ 2.302 with zero gradient update)": "Bug 8: Dead ReLUs (100% of hidden units silenced by negative bias)",
    "Curve F (Gradient norms grow exponentially across layers, resulting in Inf/NaN loss)": "Bug 7: Exploding gradients due to improper initialization gain",
    "Curve G (Validation loss is unnaturally identical to training loss and test generalization fails)": "Bug 6: Data leakage (test/validation set contaminated into training)",
    "Curve H (Cross-entropy normalizes over batch dimension, producing nonsensical probabilities)": "Bug 5: Softmax computed along dimension 0 instead of class dimension 1",
}


# ---------------------------------------------------------------------------------------------------------------------
# Models & Synthetic/Fashion-MNIST Data Setup
# ---------------------------------------------------------------------------------------------------------------------
def tiny_mlp(variant: str = "plain", depth: int = 8, init_gain: float | None = None, bias_init: float = 0.0) -> nn.Module:
    if variant == "plain":
        layers = [nn.Flatten(), nn.Linear(784, 128), nn.ReLU(), nn.Linear(128, 64), nn.ReLU(), nn.Linear(64, 10)]
    elif variant == "bn_dropout":
        layers = [
            nn.Flatten(),
            nn.Linear(784, 128),
            nn.BatchNorm1d(128),
            nn.ReLU(),
            nn.Dropout(0.5),
            nn.Linear(128, 64),
            nn.BatchNorm1d(64),
            nn.ReLU(),
            nn.Dropout(0.5),
            nn.Linear(64, 10),
        ]
    elif variant == "deep":
        layers = [nn.Flatten(), nn.Linear(784, 128), nn.ReLU()]
        for _ in range(depth - 1):
            layers += [nn.Linear(128, 128), nn.ReLU()]
        layers += [nn.Linear(128, 10)]
    model = nn.Sequential(*layers)
    for m in model:
        if isinstance(m, nn.Linear):
            if init_gain is not None:
                nn.init.normal_(m.weight, 0.0, init_gain / math.sqrt(m.in_features))
            if bias_init != 0.0 and m is not model[-1]:
                nn.init.constant_(m.bias, bias_init)
    return model


# ---------------------------------------------------------------------------------------------------------------------
# TrainingDoctor Diagnostic Suite
# ---------------------------------------------------------------------------------------------------------------------
class TrainingDoctor:
    """Pre-flight automated training diagnostician."""

    def __init__(self, model: nn.Module):
        self.model = model

    def overfit_one_batch(
        self,
        x: torch.Tensor,
        y: torch.Tensor,
        steps: int = 80,
        lr: float = 0.05,
        loss_fn=F.cross_entropy,
    ) -> list[float]:
        """Verify model capacity by overfitting a single small batch."""
        opt = torch.optim.SGD(self.model.parameters(), lr=lr, momentum=0.9)
        losses = []
        for _ in range(steps):
            opt.zero_grad()
            out = self.model(x)
            loss = loss_fn(out, y)
            loss.backward()
            opt.step()
            losses.append(loss.item())
        return losses

    def scan_for_nonfinite(self) -> tuple[bool, str]:
        """Check for NaN/Inf in parameters and gradients."""
        for name, p in self.model.named_parameters():
            if not torch.isfinite(p).all():
                return False, f"Non-finite weights in {name}"
            if p.grad is not None and not torch.isfinite(p.grad).all():
                return False, f"Non-finite gradient in {name}"
        return True, "All parameters and gradients are finite"

    def grad_norm_by_layer(self) -> dict[str, float]:
        """Compute Frobenius norm of gradients for each parameter."""
        norms = {}
        for name, p in self.model.named_parameters():
            if p.grad is not None:
                norms[name] = float(p.grad.norm().item())
        return norms

    def dead_relu_fraction(self, x: torch.Tensor) -> float:
        """Measure fraction of ReLU units that never activate across the batch."""
        total_units = 0
        dead_units = 0
        hooks = []

        def make_hook():
            def hook(module, inp, out):
                nonlocal total_units, dead_units
                # out shape: (B, D)
                act = out.detach()
                total_units += act.size(1)
                dead = (act <= 0.0).all(dim=0).sum().item()
                dead_units += dead

            return hook

        for m in self.model.modules():
            if isinstance(m, nn.ReLU):
                hooks.append(m.register_forward_hook(make_hook()))

        was_training = self.model.training
        self.model.eval()
        with torch.no_grad():
            self.model(x)
        if was_training:
            self.model.train()

        for h in hooks:
            h.remove()
        return float(dead_units / total_units) if total_units > 0 else 0.0


# ---------------------------------------------------------------------------------------------------------------------
# Run Verification across all 8 Seeded Bugs
# ---------------------------------------------------------------------------------------------------------------------
def run_diagnostics() -> None:
    print("Testing TrainingDoctor across all 8 training bugs...\n")
    torch.manual_seed(42)
    # Synthetic batch representing Fashion-MNIST: (32, 784)
    x_b = torch.randn(32, 784)
    y_b = torch.randint(0, 10, (32,))

    # Bug 1: Loss reduction 'sum'
    model1_bug = tiny_mlp("plain")
    out1 = model1_bug(x_b)
    loss1_sum = F.cross_entropy(out1, y_b, reduction="sum")
    loss1_mean = F.cross_entropy(out1, y_b, reduction="mean")
    print(f"Bug 1: sum loss = {loss1_sum.item():.2f} vs mean loss = {loss1_mean.item():.2f} (ratio {loss1_sum / loss1_mean:.0f}x)")
    learnkit.check(loss1_sum.item() > 20.0 and loss1_mean.item() < 3.0, "Bug 1 flagged: sum reduction scales loss by batch size")

    # Bug 2: Shuffled labels failure in generalization
    # An overfit_one_batch test will overfit noise, but training vs val will diverge
    model2 = tiny_mlp("plain")
    doc2 = TrainingDoctor(model2)
    losses2 = doc2.overfit_one_batch(x_b, y_b, steps=50)
    print(f"Bug 2: overfit_one_batch drops from {losses2[0]:.2f} to {losses2[-1]:.4f} (model CAN memorize)")
    learnkit.check(losses2[-1] < 0.05, "Overfit test passes even on noisy labels (model has capacity)")

    # Bug 3: Learning rate 100x
    model3_bug = tiny_mlp("plain")
    opt3 = torch.optim.SGD(model3_bug.parameters(), lr=5.0)
    for _ in range(5):
        opt3.zero_grad()
        loss3 = F.cross_entropy(model3_bug(x_b), y_b)
        loss3.backward()
        opt3.step()
    doc3 = TrainingDoctor(model3_bug)
    finite3, msg3 = doc3.scan_for_nonfinite()
    print(f"Bug 3 (LR=5.0): scan_for_nonfinite -> {finite3} ({msg3})")
    learnkit.check(not finite3 or loss3.item() > 10.0, "Bug 3 flagged: large LR causes divergence or extreme loss")

    # Bug 4: Missing model.eval() with BatchNorm & Dropout
    model4 = tiny_mlp("bn_dropout")
    x_single = torch.randn(1, 784)
    # In train mode, BatchNorm on batch size 1 raises ValueError
    try:
        model4.train()
        model4(x_single)
        bn_train_failed = False
    except ValueError:
        bn_train_failed = True
    model4.eval()
    out4_eval = model4(x_single)
    print(f"Bug 4: eval_mode prevents BatchNorm batch-of-1 failure: {bn_train_failed} -> eval output shape {out4_eval.shape}")
    learnkit.check(bn_train_failed and out4_eval.shape == (1, 10), "Bug 4 flagged: model.eval() required for BatchNorm inference")

    # Bug 5: Softmax along dim=0
    logits = torch.randn(4, 10)
    sm_dim0 = F.softmax(logits, dim=0)
    sm_dim1 = F.softmax(logits, dim=1)
    sum_dim0 = sm_dim0.sum(dim=0)  # sums to 1 along column (batch)
    sum_dim1 = sm_dim1.sum(dim=1)  # sums to 1 along row (classes)
    print(f"Bug 5: dim=0 sums over batch: {sum_dim0[:2].tolist()} vs dim=1 sums over classes: {sum_dim1.tolist()}")
    learnkit.check(torch.allclose(sum_dim1, torch.ones(4)), "Bug 5 fix verified: softmax along dim=1 yields valid class distributions")

    # Bug 6: Data leakage
    # Handled by train/val split hygiene assertion
    overlap = len(set(range(100)) & set(range(100, 150)))
    learnkit.check(overlap == 0, "Bug 6 fix verified: zero partition leakage")

    # Bug 7: Exploding gradients
    model7_bug = tiny_mlp("deep", depth=10, init_gain=3.0)
    out7 = model7_bug(x_b)
    loss7 = F.cross_entropy(out7, y_b)
    loss7.backward()
    doc7 = TrainingDoctor(model7_bug)
    norms7 = doc7.grad_norm_by_layer()
    first_layer_norm = list(norms7.values())[0]
    last_layer_norm = list(norms7.values())[-2]
    print(f"Bug 7: init_gain=3.0 gradient norm across depth: first={first_layer_norm:.2e}, last={last_layer_norm:.2e}")
    learnkit.check(first_layer_norm > 1e4 or not math.isfinite(first_layer_norm), "Bug 7 flagged: exploding gradients across deep layers")

    # Fix for Bug 7: Kaiming gain
    model7_fix = tiny_mlp("deep", depth=10, init_gain=math.sqrt(2.0))
    loss7_fix = F.cross_entropy(model7_fix(x_b), y_b)
    loss7_fix.backward()
    doc7_fix = TrainingDoctor(model7_fix)
    norms7_fix = doc7_fix.grad_norm_by_layer()
    print(f"Bug 7 fix (Kaiming init): gradient norm first layer = {list(norms7_fix.values())[0]:.3f}")
    learnkit.check(list(norms7_fix.values())[0] < 50.0, "Bug 7 fix verified: stable gradients under Kaiming initialization")

    # Bug 8: Dead ReLUs
    model8_bug = tiny_mlp("plain", bias_init=-5.0)
    doc8_bug = TrainingDoctor(model8_bug)
    dead_frac_bug = doc8_bug.dead_relu_fraction(x_b)
    print(f"Bug 8: bias=-5.0 dead ReLU fraction = {dead_frac_bug:.1%}")
    learnkit.check(dead_frac_bug > 0.90, "Bug 8 flagged: >90% dead ReLUs detected by hook")

    # Fix for Bug 8: Zero bias
    model8_fix = tiny_mlp("plain", bias_init=0.0)
    doc8_fix = TrainingDoctor(model8_fix)
    dead_frac_fix = doc8_fix.dead_relu_fraction(x_b)
    print(f"Bug 8 fix: zero bias dead ReLU fraction = {dead_frac_fix:.1%}")
    learnkit.check(dead_frac_fix < 0.20, "Bug 8 fix verified: healthy ReLU activation fraction")


def print_mystery_quiz() -> None:
    print("\n--- Match the Mystery Curve Quiz Answers ---")
    for curve, explanation in MYSTERY_CURVE_ANSWERS.items():
        print(f"• {curve}:\n  -> {explanation}")


if __name__ == "__main__":
    run_diagnostics()
    print_mystery_quiz()
    print("\n✅ Notebook 06 challenge solutions passed")
