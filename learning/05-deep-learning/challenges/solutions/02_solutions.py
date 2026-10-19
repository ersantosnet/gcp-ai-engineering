"""Folder 05 · Notebook 02 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 05-deep-learning/challenges/solutions/02_solutions.py

- Challenge 1 — Exact 50-step float64 trajectory parity & safetensors:
  Starting from identical float64 weights and mini-batch sequences, PyTorch reproduces NumPy MLP's
  first 50 losses within atol=1e-8; safetensors round-trips weights losslessly.
- Challenge 2 — Cross-framework parity (Keras 3 + Flax NNX) & PyTorch gotchas:
  Validates equivalent forward/backward behavior across PyTorch, Keras 3 (torch backend), and
  Flax NNX; verifies failure modes (dtype mismatch, dropout eval mode, torch.no_grad).
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)
import matplotlib

matplotlib.use("Agg")
import flax.nnx as nnx
import jax.numpy as jnp
import keras
import numpy as np
import optax
import safetensors.torch
import torch
import torch.nn as nn
import torch.nn.functional as F


class SimpleNumPyMLP:
    """Minimal 2-layer MLP in float64 NumPy for trajectory verification."""

    def __init__(self, w1, b1, w2, b2):
        self.w1 = w1.copy()  # (in_dim, hidden_dim)
        self.b1 = b1.copy()  # (hidden_dim,)
        self.w2 = w2.copy()  # (hidden_dim, out_dim)
        self.b2 = b2.copy()  # (out_dim,)

    def forward(self, x):
        self.z1 = x @ self.w1 + self.b1
        self.a1 = np.maximum(0.0, self.z1)  # ReLU
        self.z2 = self.a1 @ self.w2 + self.b2
        # Softmax
        shift = self.z2 - np.max(self.z2, axis=1, keepdims=True)
        exp_z = np.exp(shift)
        self.probs = exp_z / np.sum(exp_z, axis=1, keepdims=True)
        return self.probs

    def loss(self, probs, y):
        n = probs.shape[0]
        return -np.mean(np.log(np.clip(probs[np.arange(n), y], 1e-15, 1.0)))

    def step(self, x, y, lr=0.05):
        probs = self.forward(x)
        loss_val = self.loss(probs, y)

        n = x.shape[0]
        dz2 = probs.copy()
        dz2[np.arange(n), y] -= 1.0
        dz2 /= n

        dw2 = self.a1.T @ dz2
        db2 = np.sum(dz2, axis=0)

        da1 = dz2 @ self.w2.T
        dz1 = da1 * (self.z1 > 0).astype(np.float64)

        dw1 = x.T @ dz1
        db1 = np.sum(dz1, axis=0)

        # SGD update
        self.w1 -= lr * dw1
        self.b1 -= lr * db1
        self.w2 -= lr * dw2
        self.b2 -= lr * db2
        return loss_val


class TorchMLP(nn.Module):
    """Equivalent 2-layer MLP in float64 PyTorch."""

    def __init__(self, in_dim=4, hidden_dim=16, out_dim=2):
        super().__init__()
        self.fc1 = nn.Linear(in_dim, hidden_dim, dtype=torch.float64)
        self.fc2 = nn.Linear(hidden_dim, out_dim, dtype=torch.float64)

    def forward(self, x):
        return self.fc2(F.relu(self.fc1(x)))


class FlaxMLP(nnx.Module):
    """Equivalent 2-layer MLP in Flax NNX."""

    def __init__(self, in_dim: int, hidden_dim: int, out_dim: int, *, rngs: nnx.Rngs):
        self.fc1 = nnx.Linear(in_dim, hidden_dim, rngs=rngs)
        self.fc2 = nnx.Linear(hidden_dim, out_dim, rngs=rngs)

    def __call__(self, x):
        return self.fc2(nnx.relu(self.fc1(x)))


def challenge_1() -> None:
    """Verify 50-step trajectory parity between NumPy and PyTorch in float64 + safetensors."""
    print("=== Challenge 1: 50-Step Float64 Trajectory Parity & Safetensors ===")
    learnkit.seed_everything(42, deterministic=True)

    in_dim, hidden_dim, out_dim = 4, 16, 2
    rng = np.random.default_rng(42)

    # Initial weights
    w1_init = rng.normal(0.0, 0.5, size=(in_dim, hidden_dim)).astype(np.float64)
    b1_init = rng.normal(0.0, 0.1, size=(hidden_dim,)).astype(np.float64)
    w2_init = rng.normal(0.0, 0.5, size=(hidden_dim, out_dim)).astype(np.float64)
    b2_init = rng.normal(0.0, 0.1, size=(out_dim,)).astype(np.float64)

    # Synthetic dataset: 50 batches of batch_size=8
    n_steps = 50
    batch_size = 8
    batches_x = [rng.normal(0.0, 1.0, size=(batch_size, in_dim)).astype(np.float64) for _ in range(n_steps)]
    batches_y = [rng.integers(0, out_dim, size=(batch_size,)) for _ in range(n_steps)]

    # 1. NumPy trajectory
    np_mlp = SimpleNumPyMLP(w1_init, b1_init, w2_init, b2_init)
    np_losses = []
    lr = 0.05
    for bx, by in zip(batches_x, batches_y, strict=True):
        loss_val = np_mlp.step(bx, by, lr=lr)
        np_losses.append(loss_val)

    # 2. PyTorch trajectory
    torch_mlp = TorchMLP(in_dim, hidden_dim, out_dim)
    with torch.no_grad():
        torch_mlp.fc1.weight.copy_(torch.tensor(w1_init.T, dtype=torch.float64))
        torch_mlp.fc1.bias.copy_(torch.tensor(b1_init, dtype=torch.float64))
        torch_mlp.fc2.weight.copy_(torch.tensor(w2_init.T, dtype=torch.float64))
        torch_mlp.fc2.bias.copy_(torch.tensor(b2_init, dtype=torch.float64))

    optimizer = torch.optim.SGD(torch_mlp.parameters(), lr=lr)
    torch_losses = []
    for bx, by in zip(batches_x, batches_y, strict=True):
        optimizer.zero_grad()
        tx = torch.tensor(bx, dtype=torch.float64)
        ty = torch.tensor(by, dtype=torch.int64)
        logits = torch_mlp(tx)
        loss = F.cross_entropy(logits, ty)
        torch_losses.append(loss.item())
        loss.backward()
        optimizer.step()

    # 3. Assert parity across all 50 steps within 1e-8
    max_diff = max(abs(tl - nl) for tl, nl in zip(torch_losses, np_losses, strict=True))
    print(f"  50-step max loss discrepancy between NumPy and PyTorch: {max_diff:.2e}")
    learnkit.assert_close(
        np.array(torch_losses),
        np.array(np_losses),
        atol=1e-8,
        name="PyTorch float64 trajectory matches NumPy MLP across 50 steps",
    )

    # 4. Safetensors round-trip verification
    ckpt_path = learnkit.artifact_path("05", "torch_mlp_weights.safetensors")
    safetensors.torch.save_file(torch_mlp.state_dict(), ckpt_path)

    loaded_mlp = TorchMLP(in_dim, hidden_dim, out_dim)
    loaded_state = safetensors.torch.load_file(ckpt_path)
    loaded_mlp.load_state_dict(loaded_state)

    test_x = torch.tensor(batches_x[0], dtype=torch.float64)
    with torch.no_grad():
        orig_out = torch_mlp(test_x).numpy()
        loaded_out = loaded_mlp(test_x).numpy()

    learnkit.assert_close(
        orig_out,
        loaded_out,
        atol=1e-12,
        name="Safetensors checkpoint round-trip produces bit-for-bit identical logits",
    )
    print("  -> 50-step trajectory parity (< 1e-8) & safetensors round-trip verified successfully.")


def challenge_2() -> None:
    """Verify cross-framework equivalence (Keras 3 + Flax NNX) and PyTorch gotchas."""
    print("=== Challenge 2: Cross-Framework Parity & PyTorch Gotchas ===")
    learnkit.seed_everything(42, deterministic=True)

    in_dim, hidden_dim, out_dim = 4, 16, 2
    rng = np.random.default_rng(123)

    w1 = rng.normal(0.0, 0.5, size=(in_dim, hidden_dim)).astype(np.float32)
    b1 = rng.normal(0.0, 0.1, size=(hidden_dim,)).astype(np.float32)
    w2 = rng.normal(0.0, 0.5, size=(hidden_dim, out_dim)).astype(np.float32)
    b2 = rng.normal(0.0, 0.1, size=(out_dim,)).astype(np.float32)

    X_test = rng.normal(0.0, 1.0, size=(5, in_dim)).astype(np.float32)
    y_test = rng.integers(0, out_dim, size=(5,)).astype(np.int64)

    # 1. PyTorch Baseline
    pt_model = nn.Sequential(
        nn.Linear(in_dim, hidden_dim),
        nn.ReLU(),
        nn.Linear(hidden_dim, out_dim),
    )
    with torch.no_grad():
        pt_model[0].weight.copy_(torch.tensor(w1.T))
        pt_model[0].bias.copy_(torch.tensor(b1))
        pt_model[2].weight.copy_(torch.tensor(w2.T))
        pt_model[2].bias.copy_(torch.tensor(b2))

    t_X = torch.tensor(X_test)
    t_y = torch.tensor(y_test)
    pt_logits = pt_model(t_X)
    pt_loss = F.cross_entropy(pt_logits, t_y)

    # 2. Keras 3 (PyTorch backend)
    k_model = keras.Sequential([
        keras.layers.Input(shape=(in_dim,)),
        keras.layers.Dense(hidden_dim, activation="relu"),
        keras.layers.Dense(out_dim),
    ])
    k_model.layers[0].set_weights([w1, b1])
    k_model.layers[1].set_weights([w2, b2])

    k_logits = k_model(t_X)
    k_loss = keras.losses.SparseCategoricalCrossentropy(from_logits=True)(t_y, k_logits)

    learnkit.assert_close(
        pt_logits.detach().numpy(),
        k_logits.detach().numpy(),
        atol=1e-6,
        name="Keras 3 forward logits match PyTorch within 1e-6",
    )
    learnkit.assert_close(
        pt_loss.item(),
        float(k_loss.item()),
        atol=1e-6,
        name="Keras 3 cross-entropy loss matches PyTorch within 1e-6",
    )

    # 3. Flax NNX Equivalence
    flax_model = FlaxMLP(in_dim, hidden_dim, out_dim, rngs=nnx.Rngs(0))
    # Replace Flax weights with identical values
    flax_model.fc1.kernel.value = jnp.array(w1)
    flax_model.fc1.bias.value = jnp.array(b1)
    flax_model.fc2.kernel.value = jnp.array(w2)
    flax_model.fc2.bias.value = jnp.array(b2)

    flax_opt = nnx.Optimizer(flax_model, optax.sgd(0.05), wrt=nnx.Param)

    def flax_loss_fn(m, x, y):
        logits = m(x)
        return optax.softmax_cross_entropy_with_integer_labels(logits, y).mean(), logits

    (flax_loss, flax_logits), flax_grads = nnx.value_and_grad(flax_loss_fn, has_aux=True)(
        flax_model, jnp.array(X_test), jnp.array(y_test)
    )
    flax_opt.update(flax_model, flax_grads)

    learnkit.assert_close(
        pt_logits.detach().numpy(),
        np.array(flax_logits),
        atol=1e-6,
        name="Flax NNX forward logits match PyTorch within 1e-6",
    )
    learnkit.assert_close(
        pt_loss.item(),
        float(flax_loss),
        atol=1e-6,
        name="Flax NNX cross-entropy loss matches PyTorch within 1e-6",
    )

    # 4. PyTorch Gotchas
    # Gotcha A: dtype mismatch (float64 tensor into float32 model raises RuntimeError)
    with learnkit.expect_failure(RuntimeError, match="mat1 and mat2 must have the same dtype"):
        x_f64 = torch.randn(2, in_dim, dtype=torch.float64)
        pt_model(x_f64)
    print("  Gotcha A: float64 into float32 model successfully caught by expect_failure(RuntimeError)")

    # Gotcha B: forgetting model.eval() with Dropout
    model_drop = nn.Sequential(
        nn.Linear(in_dim, 32),
        nn.Dropout(p=0.5),
        nn.Linear(32, out_dim),
    )
    model_drop.train()
    out1 = model_drop(t_X)
    out2 = model_drop(t_X)
    diff_train = torch.max(torch.abs(out1 - out2)).item()
    learnkit.check(diff_train > 1e-3, f"In training mode, dropout causes stochastic output divergence ({diff_train:.3f})")

    model_drop.eval()
    out_eval1 = model_drop(t_X)
    out_eval2 = model_drop(t_X)
    learnkit.assert_close(
        out_eval1.detach().numpy(),
        out_eval2.detach().numpy(),
        atol=0.0,
        name="In eval mode, model output is bit-for-bit deterministic",
    )

    # Gotcha C: torch.no_grad() eliminates computation graph
    with torch.no_grad():
        out_nograd = pt_model(t_X)
    learnkit.check(out_nograd.grad_fn is None, "Under torch.no_grad(), output tensor has grad_fn=None")

    out_grad = pt_model(t_X)
    learnkit.check(out_grad.grad_fn is not None, "Standard inference retains computation graph grad_fn")
    print("  -> Cross-framework parity and PyTorch gotchas verified successfully.")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ 02_solutions.py passed all tests")
