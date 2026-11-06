# learning-meta: {"cloud": false, "express": false, "folder": "NN", "groups": [], "minutes": 60, "number": 0, "title": "Notebook title"}
# %% tags=["license"]
# @title Copyright & License (click to expand)
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

# %% [markdown]
# # NN · Notebook title
#
# <table>
#   <tr>
#     <td style="text-align: center">
#       <a href="https://colab.research.google.com/github/ersantosnet/gcp-ai-engineering/blob/main/learning/shared/templates/notebook_template.ipynb">
#         <img width="32px" src="https://www.gstatic.com/pantheon/images/bigquery/welcome_page/colab-logo.svg" alt="Google Colaboratory logo"><br>Open in Colab
#       </a>
#     </td>
#     <td style="text-align: center">
#       <a href="https://github.com/ersantosnet/gcp-ai-engineering/blob/main/learning/shared/templates/notebook_template.ipynb">
#         <img width="32px" src="https://raw.githubusercontent.com/googleapis/python-bigquery-dataframes/refs/heads/main/third_party/logo/github-logo.png" alt="GitHub logo"><br>View on GitHub
#       </a>
#     </td>
#   </tr>
# </table>
#
# **Author:** [Eri Santos](https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
#
# > **Promise:** one sentence describing what you will be able to do after this notebook.
#
# | | |
# | :--- | :--- |
# | 🎯 **Goals** | 1) build X from scratch · 2) verify it against the library · 3) see where it shows up in AI systems |
# | ⏱️ **Time** | ≈ 60 min reading + doing · measured FAST_MODE CPU run: ≈ N min |
# | 💻 **CPU budget** | `FAST_MODE=1` finishes in ≤ 10 min on a laptop or Cloudtop CPU — no GPU needed |
# | 📋 **Prerequisites** | Concepts from Folder NN notebook MM (no files from other notebooks are needed) |
# | 📦 **Install** | From `learning/`: `uv sync --group <group>` (or `uv sync --all-groups`) |
# | 🚀 **FAST_MODE** | `FAST_MODE=1` (default) subsamples data and shortens training; `FAST_MODE=0` runs the full version |
#
# **Map:** 🧠 Intuition → 🔮 Predict → 🛠️ Build → 🔬 Verify → 🎛️ Play → 💥 Break-it → 🏭 Production → ✅ Self-check → 📚 Go deeper

# %% tags=["setup"]
# Setup — remote bootstrap (0.00 ms local no-op) + import learnkit FIRST (sets learning/.cache)
import importlib.util
import sys

if importlib.util.find_spec("learnkit") is None:
    import shutil as _shutil
    import subprocess as _sp
    import tempfile as _tempfile
    from pathlib import Path as _Path

    _repo_dir = _Path(_tempfile.gettempdir()) / "_gcp_ai_eng"
    _git = _shutil.which("git") or "/usr/bin/git"
    _sparse_dirs = ("learning/shared",)
    if not (_repo_dir / ".git").is_dir():
        _sp.run(  # noqa: S603
            [_git, "clone", "--depth=1", "--filter=blob:none", "--sparse",
             "https://github.com/ersantosnet/gcp-ai-engineering.git", str(_repo_dir)],
            check=False,
        )
        _sp.run(  # noqa: S603
            [_git, "-C", str(_repo_dir), "sparse-checkout", "set", *_sparse_dirs],
            check=False,
        )
    elif any(not (_repo_dir / _d).is_dir() for _d in _sparse_dirs):
        _sp.run(  # noqa: S603
            [_git, "-C", str(_repo_dir), "sparse-checkout", "add", *_sparse_dirs],
            check=False,
        )
    if str(_repo_dir / "learning" / "shared") not in sys.path:
        sys.path.insert(0, str(_repo_dir / "learning" / "shared"))

import learnkit  # noqa: I001

learnkit.colab_setup(folder="NN-folder-name", groups=[])
import matplotlib.pyplot as plt
import numpy as np

rng = learnkit.setup()  # seeds random / NumPy / torch (if imported) with 42 and applies the plot style
FAST_MODE = learnkit.FAST_MODE

# %% [markdown]
# The setup cell printed the learnkit version, the seed and whether `FAST_MODE` is on. Every number
# below is reproducible: re-running the notebook gives the same results.
#
# ## 🧠 Intuition
#
# One picture, one analogy, no jargon. Explain the idea in plain English before any notation.

# %%
x = np.linspace(-3, 3, 200)
fig, ax = plt.subplots(figsize=(6, 3))
ax.plot(x, x**2, label="a simple bowl: $f(x) = x^2$")
ax.set_xlabel("x")
ax.set_ylabel("f(x)")
ax.set_title("One picture worth a page of notation")
ax.legend()
plt.show()

# %% [markdown]
# **What to notice:** interpret the picture in one or two sentences — never leave a plot uninterpreted.
#
# ## 🔮 Predict
#
# Before running the experiment, write down what you expect to happen. Wrong guesses are the point —
# they show you exactly which part of your mental model to fix.

# %%
my_prediction = "write your guess here before running the next cells"

# %% [markdown]
# ## 🛠️ Build it from scratch
#
# Implement the idea in small, tested NumPy functions. Each function gets an `assert` so mistakes
# surface immediately instead of three cells later.

# %%
def mean_squared_error(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Average of squared differences — written out so every step is visible."""
    diff = np.asarray(y_true, dtype=float) - np.asarray(y_pred, dtype=float)
    return float(np.mean(diff**2))


assert mean_squared_error([1, 2, 3], [1, 2, 3]) == 0.0
assert mean_squared_error([0, 0], [1, 3]) == 5.0
y_true = rng.normal(size=100)
y_pred = y_true + rng.normal(scale=0.1, size=100)
print(f"from-scratch MSE = {mean_squared_error(y_true, y_pred):.6f}")

# %% [markdown]
# Interpret the result: with noise of standard deviation 0.1 we expect an MSE close to 0.1² = 0.01.
#
# ## 🔬 Verify against the library
#
# A from-scratch implementation is only trustworthy once it matches a reference implementation.

# %%
from sklearn.metrics import mean_squared_error as sk_mse

learnkit.assert_close(mean_squared_error(y_true, y_pred), sk_mse(y_true, y_pred), rtol=1e-12, name="MSE vs scikit-learn")

# %% [markdown]
# The ✅ line shows the maximum absolute difference: our version and scikit-learn agree to machine precision.
#
# ## 🎛️ Play
#
# Change the knobs and watch what happens. A static sweep is saved with the notebook; the slider below
# it is live when you run the notebook yourself (saved widget output is stripped to keep files small).

# %%
import ipywidgets as widgets


def explore(noise: float = 0.1) -> None:
    pred = y_true + np.random.default_rng(0).normal(scale=noise, size=y_true.size)
    print(f"noise={noise:.2f} → MSE={mean_squared_error(y_true, pred):.4f} (expected ≈ {noise**2:.4f})")


for level in (0.05, 0.1, 0.2, 0.4):  # static sweep: visible on GitHub and in headless runs
    explore(level)
_ = widgets.interact(explore, noise=widgets.FloatSlider(value=0.1, min=0.0, max=1.0, step=0.05, description="noise"))

# %% [markdown]
# MSE grows with the *square* of the noise level: doubling the noise quadruples the error.
#
# ## 💥 Break-it lab
#
# A seeded failure: read the error, diagnose it, then apply the fix. Cells that fail on purpose carry
# the `raises-exception` tag so the notebook still runs top to bottom.

# %% tags=["raises-exception"]
# 💥 Shapes that do not match: 100 targets vs 99 predictions
sk_mse(y_true, y_pred[:-1])

# %% [markdown]
# **Diagnosis:** scikit-learn refuses to compare arrays of different lengths. **Fix:** align the arrays
# (here, use the full prediction vector). `learnkit.expect_failure` shows the same failure without a traceback:

# %%
with learnkit.expect_failure(ValueError, match="inconsistent numbers of samples"):
    sk_mse(y_true, y_pred[:-1])
print(f"fixed: MSE = {sk_mse(y_true, y_pred):.6f}")

# %% [markdown]
# ## 🏭 Where this shows up in production AI systems
#
# Connect the concept to real AI-engineering practice (routers, guardrails, RAG, evals, fine-tuning,
# cost) with one concrete scenario.
#
# ### Key takeaways
#
# - Takeaway 1, grounded in a number computed above.
# - Takeaway 2.
#
# ## ✅ Self-check
#
# 1. Question that checks the intuition?
# 2. Question that checks the from-scratch build?
# 3. Question that checks the break-it lesson?
#
# **Challenges** (solutions in the folder's `challenges/solutions/`):
#
# - 🧩 **Challenge 1:** a small extension of the build.
# - 🧩 **Challenge 2:** apply the idea to a new dataset or setting.
#
# ## 📚 Go deeper
#
# | Resource | Why read it |
# | :--- | :--- |
# | [scikit-learn User Guide](https://scikit-learn.org/stable/user_guide.html) | Official documentation for the library used above |
#
# **Ask the NotebookLM study companion:** *"Explain ... in two paragraphs and give one counter-example."*
