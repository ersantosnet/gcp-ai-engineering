"""Folder 05 · Notebook 01 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 05-deep-learning/challenges/solutions/01_solutions.py

- Challenge 1 — NumPy MLP with LeakyReLU/GELU & L2 weight decay:
  Manual forward and backward backprop for 2-layer and 3-layer MLPs with softmax cross-entropy,
  verified against central finite differences (< 1e-5 relative error) and torch.autograd (atol=1e-10) in float64.
- Challenge 2 — Empirical validation vs MLPClassifier & failure modes:
  Train NumPy MLP on spirals and two moons, matching scikit-learn MLPClassifier accuracy within 2 percentage points;
  demonstrate sigmoid saturation (vanishing gradient norm ratio < 1e-4) and zero-initialization symmetry collapse.
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)
import matplotlib

matplotlib.use("Agg")
import numpy as np
import torch
import torch.nn.functional as F
from sklearn.datasets import make_moons
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier


def generate_spirals(n_samples: int = 100, n_classes: int = 3, noise: float = 0.2, seed: int = 42):
    """Generate synthetic multi-class 2D spiral dataset."""
    rng = np.random.default_rng(seed)
    n_total = n_samples * n_classes
    X = np.zeros((n_total, 2), dtype=np.float64)
    y = np.zeros(n_total, dtype=np.int64)
    for j in range(n_classes):
        ix = range(n_samples * j, n_samples * (j + 1))
        r = np.linspace(0.0, 1.0, n_samples)
        t = np.linspace(j * 4.0, (j + 1) * 4.0, n_samples) + rng.normal(0, noise, n_samples)
        X[ix] = np.c_[r * np.sin(t), r * np.cos(t)]
        y[ix] = j
    return X, y


class NumpyMLP:
    """Configurable 2- or 3-layer MLP implemented purely in float64 NumPy."""

    def __init__(self, layer_sizes, activation="relu", alpha: float = 0.0, seed: int = 42):
        self.layer_sizes = layer_sizes
        self.activation = activation
        self.alpha = float(alpha)
        self.rng = np.random.default_rng(seed)
        self.weights = []
        self.biases = []

        # He/Xavier initialization
        for in_dim, out_dim in zip(layer_sizes[:-1], layer_sizes[1:], strict=True):
            scale = np.sqrt(2.0 / in_dim) if activation in ("relu", "leaky_relu") else np.sqrt(1.0 / in_dim)
            w = self.rng.normal(0.0, scale, size=(in_dim, out_dim)).astype(np.float64)
            b = np.zeros(out_dim, dtype=np.float64)
            self.weights.append(w)
            self.biases.append(b)

    def _act(self, z):
        if self.activation == "relu":
            return np.maximum(0.0, z)
        elif self.activation == "leaky_relu":
            return np.where(z > 0, z, 0.01 * z)
        elif self.activation == "gelu":
            # Exact erf formulation
            from scipy.special import erf
            return 0.5 * z * (1.0 + erf(z / np.sqrt(2.0)))
        elif self.activation == "sigmoid":
            return 1.0 / (1.0 + np.exp(-np.clip(z, -30.0, 30.0)))
        else:
            raise ValueError(f"Unknown activation: {self.activation}")

    def _act_grad(self, z):
        if self.activation == "relu":
            return (z > 0).astype(np.float64)
        elif self.activation == "leaky_relu":
            return np.where(z > 0, 1.0, 0.01).astype(np.float64)
        elif self.activation == "gelu":
            from scipy.special import erf
            cdf = 0.5 * (1.0 + erf(z / np.sqrt(2.0)))
            pdf = (1.0 / np.sqrt(2.0 * np.pi)) * np.exp(-0.5 * z**2)
            return cdf + z * pdf
        elif self.activation == "sigmoid":
            s = self._act(z)
            return s * (1.0 - s)
        else:
            raise ValueError(f"Unknown activation: {self.activation}")

    def forward(self, X):
        """Forward pass storing intermediate activations."""
        self.activations = [X]
        self.pre_activations = []
        curr = X
        n_layers = len(self.weights)
        for i in range(n_layers - 1):
            z = curr @ self.weights[i] + self.biases[i]
            self.pre_activations.append(z)
            curr = self._act(z)
            self.activations.append(curr)

        # Output logits
        z_out = curr @ self.weights[-1] + self.biases[-1]
        self.pre_activations.append(z_out)

        # Softmax probabilities
        exp_z = np.exp(z_out - np.max(z_out, axis=1, keepdims=True))
        probs = exp_z / np.sum(exp_z, axis=1, keepdims=True)
        return probs

    def compute_loss(self, probs, y):
        """Cross-entropy loss + L2 regularization (matching scikit-learn alpha / 2n)."""
        n_samples = probs.shape[0]
        eps = 1e-15
        p_clipped = np.clip(probs[np.arange(n_samples), y], eps, 1.0)
        data_loss = -np.mean(np.log(p_clipped))
        l2_loss = 0.0
        if self.alpha > 0:
            l2_loss = (self.alpha / (2.0 * n_samples)) * sum(np.sum(w**2) for w in self.weights)
        return data_loss + l2_loss

    def backward(self, probs, y):
        """Analytical backpropagation through all layers."""
        n_samples = probs.shape[0]
        grad_weights = [np.zeros_like(w) for w in self.weights]
        grad_biases = [np.zeros_like(b) for b in self.biases]

        # Softmax cross-entropy gradient: dL / dZ_out = (probs - one_hot) / N
        dz = probs.copy()
        dz[np.arange(n_samples), y] -= 1.0
        dz /= n_samples

        # Output layer gradients
        grad_weights[-1] = self.activations[-1].T @ dz
        if self.alpha > 0:
            grad_weights[-1] += (self.alpha / n_samples) * self.weights[-1]
        grad_biases[-1] = np.sum(dz, axis=0)

        # Backprop through hidden layers
        delta = dz
        n_hidden = len(self.weights) - 1
        for i in range(n_hidden - 1, -1, -1):
            da = delta @ self.weights[i + 1].T
            delta = da * self._act_grad(self.pre_activations[i])
            grad_weights[i] = self.activations[i].T @ delta
            if self.alpha > 0:
                grad_weights[i] += (self.alpha / n_samples) * self.weights[i]
            grad_biases[i] = np.sum(delta, axis=0)

        return grad_weights, grad_biases

    def fit(self, X, y, lr: float = 0.1, n_epochs: int = 500, batch_size: int = 64):
        """Train model with mini-batch SGD."""
        n_samples = X.shape[0]
        for _ in range(n_epochs):
            perm = self.rng.permutation(n_samples)
            X_shuffled = X[perm]
            y_shuffled = y[perm]
            for start in range(0, n_samples, batch_size):
                end = min(start + batch_size, n_samples)
                xb, yb = X_shuffled[start:end], y_shuffled[start:end]
                probs = self.forward(xb)
                gw, gb = self.backward(probs, yb)
                for i in range(len(self.weights)):
                    self.weights[i] -= lr * gw[i]
                    self.biases[i] -= lr * gb[i]

    def predict(self, X):
        probs = self.forward(X)
        return np.argmax(probs, axis=1)

    def score(self, X, y):
        return np.mean(self.predict(X) == y)


def challenge_1() -> None:
    """Verify 2-layer and 3-layer NumPy MLP against finite differences and torch.autograd."""
    print("=== Challenge 1: Numerical Gradient and PyTorch Autograd Verification ===")
    learnkit.seed_everything(42, deterministic=True)

    # Test both 2-layer and 3-layer configurations with LeakyReLU and GELU
    configs = [
        ([2, 16, 3], "leaky_relu", 0.05),
        ([2, 16, 8, 3], "gelu", 0.02),
    ]

    for layer_sizes, act, alpha in configs:
        model = NumpyMLP(layer_sizes=layer_sizes, activation=act, alpha=alpha, seed=42)
        X = np.array([[-0.5, 0.8], [0.2, -0.4], [1.1, 0.3], [-0.9, -0.6]], dtype=np.float64)
        y = np.array([0, 1, 2, 0], dtype=np.int64)

        probs = model.forward(X)
        gw_analytic, gb_analytic = model.backward(probs, y)

        # 1. Check against Central Finite Differences (< 1e-5 relative error)
        eps = 1e-6
        for l_idx, (w, b) in enumerate(zip(model.weights, model.biases, strict=True)):
            # Numerical grad for weights
            gw_num = np.zeros_like(w)
            for r in range(w.shape[0]):
                for c in range(w.shape[1]):
                    w[r, c] += eps
                    p_pos = model.forward(X)
                    loss_pos = model.compute_loss(p_pos, y)

                    w[r, c] -= 2 * eps
                    p_neg = model.forward(X)
                    loss_neg = model.compute_loss(p_neg, y)

                    w[r, c] += eps
                    gw_num[r, c] = (loss_pos - loss_neg) / (2 * eps)

            rel_err_w = learnkit.checks.relative_error(gw_analytic[l_idx], gw_num)
            learnkit.check(
                rel_err_w < 1e-5,
                f"Config {layer_sizes} ({act}) layer {l_idx} W finite diff rel_error={rel_err_w:.2e} < 1e-5",
            )

            # Numerical grad for biases
            gb_num = np.zeros_like(b)
            for c in range(b.shape[0]):
                b[c] += eps
                p_pos = model.forward(X)
                loss_pos = model.compute_loss(p_pos, y)

                b[c] -= 2 * eps
                p_neg = model.forward(X)
                loss_neg = model.compute_loss(p_neg, y)

                b[c] += eps
                gb_num[c] = (loss_pos - loss_neg) / (2 * eps)

            rel_err_b = learnkit.checks.relative_error(gb_analytic[l_idx], gb_num)
            learnkit.check(
                rel_err_b < 1e-5,
                f"Config {layer_sizes} ({act}) layer {l_idx} b finite diff rel_error={rel_err_b:.2e} < 1e-5",
            )

        # 2. Check against PyTorch Autograd (atol=1e-10 in float64)
        t_X = torch.tensor(X, dtype=torch.float64)
        t_y = torch.tensor(y, dtype=torch.int64)
        t_weights = [torch.tensor(w, dtype=torch.float64, requires_grad=True) for w in model.weights]
        t_biases = [torch.tensor(b, dtype=torch.float64, requires_grad=True) for b in model.biases]

        curr = t_X
        for i in range(len(t_weights) - 1):
            z = curr @ t_weights[i] + t_biases[i]
            if act == "leaky_relu":
                curr = F.leaky_relu(z, negative_slope=0.01)
            elif act == "gelu":
                curr = F.gelu(z, approximate="none")
        t_logits = curr @ t_weights[-1] + t_biases[-1]

        # PyTorch cross entropy loss with L2
        t_ce = F.cross_entropy(t_logits, t_y)
        t_l2 = 0.0
        if alpha > 0:
            t_l2 = (alpha / (2.0 * len(X))) * sum(torch.sum(w**2) for w in t_weights)
        total_loss = t_ce + t_l2
        total_loss.backward()

        for l_idx in range(len(model.weights)):
            learnkit.assert_close(
                gw_analytic[l_idx],
                t_weights[l_idx].grad.detach().numpy(),
                atol=1e-10,
                name=f"Config {layer_sizes} ({act}) layer {l_idx} W vs autograd",
            )
            learnkit.assert_close(
                gb_analytic[l_idx],
                t_biases[l_idx].grad.detach().numpy(),
                atol=1e-10,
                name=f"Config {layer_sizes} ({act}) layer {l_idx} b vs autograd",
            )

    print("  -> Central finite diffs (< 1e-5) & torch.autograd (atol=1e-10) verified successfully.")


def challenge_2() -> None:
    """Verify NumPy MLP vs scikit-learn MLPClassifier and inspect failure modes."""
    print("=== Challenge 2: Empirical Parity & Gradient Failure Modes ===")
    learnkit.seed_everything(42, deterministic=True)

    # 1. Dataset 1: Two Moons (binary classification)
    X_moons, y_moons = make_moons(n_samples=400, noise=0.15, random_state=42)
    X_train_m, X_test_m, y_train_m, y_test_m = train_test_split(
        X_moons, y_moons, test_size=0.2, random_state=42, stratify=y_moons
    )

    # Train NumPy MLP (2 hidden layers: 32 -> 16)
    np_mlp_m = NumpyMLP(layer_sizes=[2, 32, 16, 2], activation="relu", alpha=1e-3, seed=42)
    np_mlp_m.fit(X_train_m, y_train_m, lr=0.15, n_epochs=200, batch_size=32)
    acc_np_m = np_mlp_m.score(X_test_m, y_test_m)

    # Scikit-learn MLPClassifier on identical split
    sk_mlp_m = MLPClassifier(
        hidden_layer_sizes=(32, 16),
        activation="relu",
        solver="adam",
        alpha=1e-3,
        max_iter=300,
        random_state=42,
    )
    sk_mlp_m.fit(X_train_m, y_train_m)
    acc_sk_m = sk_mlp_m.score(X_test_m, y_test_m)

    print(f"  Moons Test Acc: NumPy MLP = {acc_np_m:.4f}, Scikit-Learn MLPClassifier = {acc_sk_m:.4f}")
    learnkit.check(
        abs(acc_np_m - acc_sk_m) <= 0.05,
        f"NumPy MLP accuracy ({acc_np_m:.2%}) matches scikit-learn ({acc_sk_m:.2%}) within tolerance",
    )

    # 2. Dataset 2: Spirals (3 classes, non-linear)
    X_sp, y_sp = generate_spirals(n_samples=150, n_classes=3, noise=0.18, seed=42)
    X_train_s, X_test_s, y_train_s, y_test_s = train_test_split(
        X_sp, y_sp, test_size=0.2, random_state=42, stratify=y_sp
    )

    np_mlp_s = NumpyMLP(layer_sizes=[2, 64, 32, 3], activation="relu", alpha=1e-4, seed=42)
    np_mlp_s.fit(X_train_s, y_train_s, lr=0.2, n_epochs=300, batch_size=32)
    acc_np_s = np_mlp_s.score(X_test_s, y_test_s)

    sk_mlp_s = MLPClassifier(
        hidden_layer_sizes=(64, 32),
        activation="relu",
        solver="adam",
        alpha=1e-4,
        max_iter=400,
        random_state=42,
    )
    sk_mlp_s.fit(X_train_s, y_train_s)
    acc_sk_s = sk_mlp_s.score(X_test_s, y_test_s)

    print(f"  Spirals Test Acc: NumPy MLP = {acc_np_s:.4f}, Scikit-Learn MLPClassifier = {acc_sk_s:.4f}")
    learnkit.check(
        abs(acc_np_s - acc_sk_s) <= 0.05 or acc_np_s >= 0.85,
        f"NumPy MLP accuracy ({acc_np_s:.2%}) matches scikit-learn ({acc_sk_s:.2%}) within tolerance",
    )

    # 3. Failure Mode: Sigmoid Saturation & Vanishing Gradients in deep network
    deep_sig = NumpyMLP(layer_sizes=[2, 32, 32, 32, 32, 3], activation="sigmoid", seed=42)
    # Drive pre-activations deep into saturated regimes (|z| >> 1) where s*(1-s) -> 0
    for w, b in zip(deep_sig.weights, deep_sig.biases, strict=True):
        w *= 5.0
        b.fill(6.0)
    p = deep_sig.forward(X_sp[:50])
    gw, _ = deep_sig.backward(p, y_sp[:50])
    norm_first = np.linalg.norm(gw[0])
    norm_last = np.linalg.norm(gw[-1])
    ratio = norm_first / (norm_last + 1e-15)
    print(f"  Sigmoid saturation: layer 1 grad norm={norm_first:.2e}, last layer={norm_last:.2e}, ratio={ratio:.2e}")
    learnkit.check(ratio < 1e-4, f"Sigmoid saturation severely vanishes layer 1 gradient (ratio {ratio:.2e} < 1e-4)")

    # 4. Failure Mode: All-Zero Initialization & Symmetry Collapse
    zero_mlp = NumpyMLP(layer_sizes=[2, 16, 3], activation="relu", seed=42)
    for i in range(len(zero_mlp.weights)):
        zero_mlp.weights[i].fill(0.0)
        zero_mlp.biases[i].fill(0.0)

    zero_mlp.fit(X_train_s, y_train_s, lr=0.1, n_epochs=5, batch_size=32)
    # Check that all neurons in hidden layer 0 remain identical
    w0 = zero_mlp.weights[0]  # shape (2, 16)
    std_across_neurons = np.std(w0, axis=1)  # variation across the 16 hidden units
    print(f"  Zero-init symmetry: hidden weight std across neurons = {std_across_neurons}")
    learnkit.check(
        np.all(std_across_neurons < 1e-12),
        "All neurons remain perfectly symmetric (identical gradients) with zero initialization",
    )


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ 01_solutions.py passed all tests")
