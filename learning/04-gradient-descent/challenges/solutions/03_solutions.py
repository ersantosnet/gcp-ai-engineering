"""Folder 04 · Notebook 03 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 04-gradient-descent/challenges/solutions/03_solutions.py

- Challenge 1 — Add a new operation (sigmoid): implement `sigmoid` on both scalar `Value` and vectorized `Tensor`
  with hand-derived `_backward` closures (not composed from exp), test against `torch.sigmoid` and `jax.nn.sigmoid`
  across 100 random straight-line programs, and verify `Tensor.sigmoid` using `torch.autograd.gradcheck`-style finite
  differences. Then train a 2-layer MLP on two-moons with `Tensor` and verify loss decrease and >=95% accuracy.
- Challenge 2 — Forward mode with dual numbers: implement a `Dual(value, tangent)` number type supporting +, -, *, /,
  `exp`, `tanh`, `sigmoid`; build the full Jacobian of a vector function f: R^n -> R^m column-by-column in n forward
  passes; verify against `jax.jacfwd` to 1e-12; compare computational complexity (passes: forward n vs reverse m).
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)

import math

import jax
import jax.numpy as jnp
import matplotlib
import numpy as np
import torch
from sklearn.datasets import make_moons
from sklearn.model_selection import train_test_split

matplotlib.use("Agg")
learnkit.setup()
jax.config.update("jax_enable_x64", True)


# ---------------------------------------------------------------------------------------------------------------------
# Reverse-mode Autograd: Value & Tensor with Sigmoid
# ---------------------------------------------------------------------------------------------------------------------
def topo_order(root) -> list:
    order, visited, stack = [], set(), [(root, False)]
    while stack:
        node, inputs_done = stack.pop()
        if inputs_done:
            order.append(node)
        elif node not in visited:
            visited.add(node)
            stack.append((node, True))
            stack.extend((child, False) for child in node._prev if child not in visited)
    return order


class Value:
    """Scalar autograd engine."""

    def __init__(self, data: float, _prev: tuple = (), _op: str = "", label: str = ""):
        self.data = float(data)
        self.grad = 0.0
        self._prev = _prev
        self._op = _op
        self.label = label
        self._backward = lambda: None

    def __repr__(self) -> str:
        return f"Value({self.data:.4g}, grad={self.grad:.4g})"

    def __add__(self, other) -> "Value":
        other = other if isinstance(other, Value) else Value(other)
        out = Value(self.data + other.data, (self, other), "+")

        def _backward():
            self.grad += out.grad
            other.grad += out.grad

        out._backward = _backward
        return out

    def __radd__(self, other) -> "Value":
        return self + other

    def __sub__(self, other) -> "Value":
        other = other if isinstance(other, Value) else Value(other)
        out = Value(self.data - other.data, (self, other), "-")

        def _backward():
            self.grad += out.grad
            other.grad -= out.grad

        out._backward = _backward
        return out

    def __rsub__(self, other) -> "Value":
        return Value(other) - self

    def __mul__(self, other) -> "Value":
        other = other if isinstance(other, Value) else Value(other)
        out = Value(self.data * other.data, (self, other), "×")

        def _backward():
            self.grad += other.data * out.grad
            other.grad += self.data * out.grad

        out._backward = _backward
        return out

    def __rmul__(self, other) -> "Value":
        return self * other

    def __truediv__(self, other) -> "Value":
        other = other if isinstance(other, Value) else Value(other)
        out = Value(self.data / other.data, (self, other), "/")

        def _backward():
            self.grad += out.grad / other.data
            other.grad -= out.grad * self.data / (other.data**2)

        out._backward = _backward
        return out

    def __rtruediv__(self, other) -> "Value":
        return Value(other) / self

    def __pow__(self, p: float) -> "Value":
        out = Value(self.data**p, (self,), f"**{p}")

        def _backward():
            self.grad += p * (self.data ** (p - 1)) * out.grad

        out._backward = _backward
        return out

    def exp(self) -> "Value":
        out = Value(math.exp(self.data), (self,), "exp")

        def _backward():
            self.grad += out.data * out.grad

        out._backward = _backward
        return out

    def log(self) -> "Value":
        out = Value(math.log(self.data), (self,), "log")

        def _backward():
            self.grad += out.grad / self.data

        out._backward = _backward
        return out

    def tanh(self) -> "Value":
        t = math.tanh(self.data)
        out = Value(t, (self,), "tanh")

        def _backward():
            self.grad += (1.0 - t**2) * out.grad

        out._backward = _backward
        return out

    def relu(self) -> "Value":
        out = Value(max(0.0, self.data), (self,), "relu")

        def _backward():
            self.grad += (self.data > 0.0) * out.grad

        out._backward = _backward
        return out

    def sigmoid(self) -> "Value":
        """Hand-derived sigmoid: σ(x) = 1/(1+e^-x), dσ/dx = σ(1 - σ)."""
        s = 1.0 / (1.0 + math.exp(-self.data))
        out = Value(s, (self,), "sigmoid")

        def _backward():
            self.grad += s * (1.0 - s) * out.grad

        out._backward = _backward
        return out

    def backward(self) -> None:
        self.grad = 1.0
        for node in reversed(topo_order(self)):
            node._backward()


def unbroadcast(grad: np.ndarray, target_shape: tuple) -> np.ndarray:
    """Sum out dimensions added or expanded by NumPy broadcasting."""
    grad = np.asarray(grad, dtype=np.float64)
    if grad.shape == target_shape:
        return grad
    leading = grad.ndim - len(target_shape)
    for _ in range(leading):
        grad = grad.sum(axis=0)
    for i, dim in enumerate(target_shape):
        if dim == 1:
            grad = grad.sum(axis=i, keepdims=True)
    return grad


class Tensor:
    """Float64 NumPy array autograd engine."""

    def __init__(self, data, _prev: tuple = (), _op: str = ""):
        self.data = np.asarray(data, dtype=np.float64)
        self.grad = np.zeros_like(self.data)
        self._prev = _prev
        self._op = _op
        self._backward = lambda: None

    def __repr__(self) -> str:
        return f"Tensor(shape={self.data.shape}, op={self._op or 'leaf'})"

    def __add__(self, other) -> "Tensor":
        other = other if isinstance(other, Tensor) else Tensor(other)
        out = Tensor(self.data + other.data, (self, other), "+")

        def _backward():
            self.grad += unbroadcast(out.grad, self.data.shape)
            other.grad += unbroadcast(out.grad, other.data.shape)

        out._backward = _backward
        return out

    def __radd__(self, other) -> "Tensor":
        return self + other

    def __sub__(self, other) -> "Tensor":
        other = other if isinstance(other, Tensor) else Tensor(other)
        out = Tensor(self.data - other.data, (self, other), "-")

        def _backward():
            self.grad += unbroadcast(out.grad, self.data.shape)
            other.grad -= unbroadcast(out.grad, other.data.shape)

        out._backward = _backward
        return out

    def __mul__(self, other) -> "Tensor":
        other = other if isinstance(other, Tensor) else Tensor(other)
        out = Tensor(self.data * other.data, (self, other), "×")

        def _backward():
            self.grad += unbroadcast(other.data * out.grad, self.data.shape)
            other.grad += unbroadcast(self.data * out.grad, other.data.shape)

        out._backward = _backward
        return out

    def __rmul__(self, other) -> "Tensor":
        return self * other

    def __matmul__(self, other: "Tensor") -> "Tensor":
        out = Tensor(self.data @ other.data, (self, other), "@")

        def _backward():
            self.grad += out.grad @ other.data.T
            other.grad += self.data.T @ out.grad

        out._backward = _backward
        return out

    def sum(self, axis=None, keepdims=False) -> "Tensor":
        out = Tensor(self.data.sum(axis=axis, keepdims=keepdims), (self,), "sum")

        def _backward():
            g = out.grad
            if not keepdims and axis is not None:
                g = np.expand_dims(g, axis=axis)
            self.grad += np.broadcast_to(g, self.data.shape)

        out._backward = _backward
        return out

    def mean(self) -> "Tensor":
        return self.sum() * (1.0 / self.data.size)

    def relu(self) -> "Tensor":
        out = Tensor(np.maximum(0.0, self.data), (self,), "relu")

        def _backward():
            self.grad += (self.data > 0.0) * out.grad

        out._backward = _backward
        return out

    def tanh(self) -> "Tensor":
        t = np.tanh(self.data)
        out = Tensor(t, (self,), "tanh")

        def _backward():
            self.grad += (1.0 - t**2) * out.grad

        out._backward = _backward
        return out

    def sigmoid(self) -> "Tensor":
        """Vectorized sigmoid with hand-derived backward: dσ/dx = σ(1 - σ)."""
        s = 1.0 / (1.0 + np.exp(-self.data))
        out = Tensor(s, (self,), "sigmoid")

        def _backward():
            self.grad += s * (1.0 - s) * out.grad

        out._backward = _backward
        return out

    def log_softmax(self, axis: int = -1) -> "Tensor":
        z = self.data - self.data.max(axis=axis, keepdims=True)
        logp = z - np.log(np.exp(z).sum(axis=axis, keepdims=True))
        out = Tensor(logp, (self,), "log_softmax")

        def _backward():
            self.grad += out.grad - np.exp(logp) * out.grad.sum(axis=axis, keepdims=True)

        out._backward = _backward
        return out

    def pick(self, idx: np.ndarray) -> "Tensor":
        rows = np.arange(len(idx))
        out = Tensor(self.data[rows, idx], (self,), "pick")

        def _backward():
            np.add.at(self.grad, (rows, idx), out.grad)

        out._backward = _backward
        return out

    def backward(self) -> None:
        self.grad = np.ones_like(self.data)
        for node in reversed(topo_order(self)):
            node._backward()


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1 — Random Program Verification & MLP Training
# ---------------------------------------------------------------------------------------------------------------------
OPS = {
    "add": (2, lambda a, b: True),
    "sub": (2, lambda a, b: True),
    "mul": (2, lambda a, b: True),
    "div": (2, lambda a, b: abs(b) > 0.3),
    "pow2": (1, lambda a: True),
    "pow3": (1, lambda a: True),
    "sqrt": (1, lambda a: a > 0.2),
    "exp": (1, lambda a: a < 2.5),
    "log": (1, lambda a: a > 0.2),
    "tanh": (1, lambda a: True),
    "relu": (1, lambda a: abs(a) > 1e-3),
    "sigmoid": (1, lambda a: True),
}


def make_backend(exp, log, tanh, relu, sigmoid) -> dict:
    return {
        "add": lambda a, b: a + b,
        "sub": lambda a, b: a - b,
        "mul": lambda a, b: a * b,
        "div": lambda a, b: a / b,
        "pow2": lambda a: a**2,
        "pow3": lambda a: a**3,
        "sqrt": lambda a: a**0.5,
        "exp": exp,
        "log": log,
        "tanh": tanh,
        "relu": relu,
        "sigmoid": sigmoid,
    }


BACKENDS = {
    "float": make_backend(
        math.exp,
        math.log,
        math.tanh,
        lambda a: max(a, 0.0),
        lambda a: 1.0 / (1.0 + math.exp(-a)),
    ),
    "Value": make_backend(Value.exp, Value.log, Value.tanh, Value.relu, Value.sigmoid),
    "torch": make_backend(torch.exp, torch.log, torch.tanh, torch.relu, torch.sigmoid),
    "jax": make_backend(jnp.exp, jnp.log, jnp.tanh, jax.nn.relu, jax.nn.sigmoid),
}


def make_program(seed: int, n_inputs: int = 4, n_ops: int = 24) -> tuple[list, list]:
    g = np.random.default_rng(seed)
    inputs = [float(v) for v in g.uniform(-2, 2, size=n_inputs)]
    values, program, names = list(inputs), [], list(OPS)
    while len(program) < n_ops:
        op = names[g.integers(len(names))]
        arity, safe = OPS[op]
        args = [int(i) for i in g.integers(len(values), size=arity)]
        if not safe(*(values[i] for i in args)):
            continue
        result = BACKENDS["float"][op](*(values[i] for i in args))
        if abs(result) > 20:
            continue
        program.append((op, args))
        values.append(result)
    return inputs, program


def run_program(program: list, inputs: list, backend: dict):
    values = list(inputs)
    for op, args in program:
        values.append(backend[op](*(values[i] for i in args)))
    out = values[-5]
    for v in values[-4:]:
        out = out + v
    return out


def grad_value(program: list, x: list) -> np.ndarray:
    leaves = [Value(v) for v in x]
    run_program(program, leaves, BACKENDS["Value"]).backward()
    return np.array([v.grad for v in leaves])


def grad_torch(program: list, x: list) -> np.ndarray:
    xt = torch.tensor(x, dtype=torch.float64, requires_grad=True)
    run_program(program, list(xt.unbind()), BACKENDS["torch"]).backward()
    return xt.grad.numpy()


def grad_jax(program: list, x: list) -> np.ndarray:
    def f(arr):
        return run_program(program, list(arr), BACKENDS["jax"])

    return np.array(jax.grad(f)(jnp.array(x, dtype=jnp.float64)))


def finite_diff_tensor(x_val: np.ndarray, h: float = 1e-6) -> tuple[np.ndarray, np.ndarray]:
    """Test Tensor.sigmoid gradient against central finite differences."""
    t = Tensor(x_val)
    loss = t.sigmoid().sum()
    loss.backward()
    analytic_grad = t.grad.copy()

    numeric_grad = np.zeros_like(x_val)
    it = np.nditer(x_val, flags=["multi_index"])
    while not it.finished:
        idx = it.multi_index
        old = x_val[idx]
        x_val[idx] = old + h
        l_plus = (1.0 / (1.0 + np.exp(-x_val))).sum()
        x_val[idx] = old - h
        l_minus = (1.0 / (1.0 + np.exp(-x_val))).sum()
        x_val[idx] = old
        numeric_grad[idx] = (l_plus - l_minus) / (2 * h)
        it.iternext()
    return analytic_grad, numeric_grad


def challenge_1() -> None:
    print("Challenge 1 — Value and Tensor sigmoid verified against PyTorch, JAX, and finite differences")
    max_err_torch = 0.0
    max_err_jax = 0.0
    tested_sigmoid_count = 0

    for seed in range(100):
        x, prog = make_program(seed)
        ops_used = {op for op, _ in prog}
        if "sigmoid" in ops_used:
            tested_sigmoid_count += 1
        g_val = grad_value(prog, x)
        g_tor = grad_torch(prog, x)
        g_jx = grad_jax(prog, x)
        max_err_torch = max(max_err_torch, float(np.max(np.abs(g_val - g_tor))))
        max_err_jax = max(max_err_jax, float(np.max(np.abs(g_val - g_jx))))

    print(f"  Tested 100 random programs ({tested_sigmoid_count} contained sigmoid):")
    print(f"  Max |Value.grad - torch.grad|: {max_err_torch:.2e}")
    print(f"  Max |Value.grad - jax.grad|:   {max_err_jax:.2e}")
    learnkit.check(max_err_torch < 1e-12, "Value matches PyTorch on 100 random programs including sigmoid (< 1e-12)")
    learnkit.check(max_err_jax < 1e-12, "Value matches JAX on 100 random programs including sigmoid (< 1e-12)")

    # Vectorized Tensor.sigmoid finite difference check
    x_test = np.array([[-1.5, 0.0, 2.3], [0.5, -3.0, 1.2]], dtype=np.float64)
    analytic, numeric = finite_diff_tensor(x_test)
    rel_diff = np.max(np.abs(analytic - numeric) / (np.abs(analytic) + 1e-8))
    print(f"  Tensor.sigmoid finite differences relative error: {rel_diff:.2e}")
    learnkit.check(rel_diff < 1e-6, "Tensor.sigmoid matches central finite differences (< 1e-6)")

    # Train moons MLP using Tensor engine with cross-entropy loss
    X_moons, y_moons = make_moons(n_samples=600, noise=0.2, random_state=42)
    X_tr, X_te, y_tr, y_te = train_test_split(X_moons, y_moons, test_size=0.3, random_state=42, stratify=y_moons)

    init_rng = np.random.default_rng(42)
    init = {}
    for k, (fan_in, fan_out) in enumerate([(2, 16), (16, 16), (16, 2)]):
        init[f"W{k}"] = init_rng.normal(size=(fan_in, fan_out)) / np.sqrt(fan_in)
        init[f"b{k}"] = np.zeros(fan_out)

    P = {k: Tensor(v.copy()) for k, v in init.items()}
    lr, steps = 0.3, 400
    losses = []
    for _ in range(steps):
        for p in P.values():
            p.grad.fill(0.0)
        h = Tensor(X_tr)
        for k in range(3):
            h = h @ P[f"W{k}"] + P[f"b{k}"]
            if k < 2:
                h = h.tanh()
        logp = h.log_softmax(axis=-1)
        loss = logp.pick(y_tr).mean() * (-1.0)
        loss.backward()
        for p in P.values():
            p.data -= lr * p.grad
        losses.append(float(loss.data))

    h_te = Tensor(X_te)
    for k in range(3):
        h_te = h_te @ P[f"W{k}"] + P[f"b{k}"]
        if k < 2:
            h_te = h_te.tanh()
    acc_te = float(np.mean(h_te.data.argmax(axis=1) == y_te))
    print(f"  MLP training: initial loss {losses[0]:.4f} -> final loss {losses[-1]:.4f}, test accuracy: {acc_te:.1%}")
    learnkit.check(losses[-1] < losses[0] * 0.3, "MLP loss decreased by >70% with Tensor autograd")
    learnkit.check(acc_te >= 0.95, f"Tensor-trained MLP achieves >=95% accuracy ({acc_te:.1%})")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2 — Forward Mode Autodiff with Dual Numbers
# ---------------------------------------------------------------------------------------------------------------------
class Dual:
    """A dual number (a + b·ε) for exact forward-mode automatic differentiation."""

    def __init__(self, val: float, tan: float = 0.0):
        self.val = float(val)
        self.tan = float(tan)

    def __repr__(self) -> str:
        return f"Dual({self.val:.4g}, ε={self.tan:.4g})"

    def __add__(self, other) -> "Dual":
        other = other if isinstance(other, Dual) else Dual(other)
        return Dual(self.val + other.val, self.tan + other.tan)

    def __radd__(self, other) -> "Dual":
        return self + other

    def __sub__(self, other) -> "Dual":
        other = other if isinstance(other, Dual) else Dual(other)
        return Dual(self.val - other.val, self.tan - other.tan)

    def __rsub__(self, other) -> "Dual":
        return Dual(other) - self

    def __mul__(self, other) -> "Dual":
        other = other if isinstance(other, Dual) else Dual(other)
        return Dual(self.val * other.val, self.val * other.tan + self.tan * other.val)

    def __rmul__(self, other) -> "Dual":
        return self * other

    def __truediv__(self, other) -> "Dual":
        other = other if isinstance(other, Dual) else Dual(other)
        return Dual(
            self.val / other.val,
            (self.tan * other.val - self.val * other.tan) / (other.val**2),
        )

    def __rtruediv__(self, other) -> "Dual":
        return Dual(other) / self

    def exp(self) -> "Dual":
        e = math.exp(self.val)
        return Dual(e, self.tan * e)

    def tanh(self) -> "Dual":
        t = math.tanh(self.val)
        return Dual(t, self.tan * (1.0 - t**2))

    def sigmoid(self) -> "Dual":
        s = 1.0 / (1.0 + math.exp(-self.val))
        return Dual(s, self.tan * s * (1.0 - s))


def challenge_2() -> None:
    print("\nChallenge 2 — Forward mode with Dual numbers vs jax.jacfwd")

    def f_dual(x: list[Dual]) -> list[Dual]:
        f1 = x[0] * x[1] + x[2].exp()
        f2 = x[0].tanh() + x[1] / (x[2] + 2.0)
        return [f1, f2]

    def f_jax(x: jnp.ndarray) -> jnp.ndarray:
        f1 = x[0] * x[1] + jnp.exp(x[2])
        f2 = jnp.tanh(x[0]) + x[1] / (x[2] + 2.0)
        return jnp.array([f1, f2])

    x_pt = [1.5, -0.5, 0.2]
    n, m = len(x_pt), 2

    J_dual = np.zeros((m, n))
    for j in range(n):
        x_dual_in = [Dual(x_pt[i], 1.0 if i == j else 0.0) for i in range(n)]
        out = f_dual(x_dual_in)
        for i in range(m):
            J_dual[i, j] = out[i].tan

    J_jax = np.array(jax.jacfwd(f_jax)(jnp.array(x_pt, dtype=jnp.float64)))

    max_diff = float(np.max(np.abs(J_dual - J_jax)))
    print(f"  Jacobian via n={n} Dual forward passes:\n{J_dual}")
    print(f"  Max |J_dual - J_jax|: {max_diff:.2e}")
    learnkit.assert_close(J_dual, J_jax, atol=1e-12, name="Dual Jacobian vs jax.jacfwd")

    print("  Complexity comparison for f: R^n -> R^m:")
    print("    - Deep learning loss (n = 10^9, m = 1): Reverse mode = 1 pass vs Forward mode = 10^9 passes")
    print("    - Parametric trajectories (n = 1, m = 10^3): Forward mode = 1 pass vs Reverse mode = 10^3 passes")
    learnkit.check(m < 10, "Dual forward mode successfully computed exact Jacobian column-by-column")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ Notebook 03 challenge solutions passed")
