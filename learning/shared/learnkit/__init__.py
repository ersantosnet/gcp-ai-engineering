"""learnkit — tiny helpers shared by every notebook in ``learning/``.

Start every notebook with::

    import learnkit                     # import before transformers/torch: sets cache directories
    rng = learnkit.setup()              # seed 42 + plot style; returns a NumPy Generator
    FAST_MODE = learnkit.FAST_MODE      # True unless FAST_MODE=0

Importing learnkit only sets *defaults*: Hugging Face, torch, tiktoken, Keras, matplotlib and
IPython caches all point inside ``learning/.cache/`` so downloads are shared across notebooks and
nothing is written to your home directory.

Submodules: ``checks``, ``data``, ``llm``, ``meters``, ``plots``, ``stats`` and ``calculators``
(LLM memory/compute/serving arithmetic) are imported with the package. ``learnkit.models`` (the shared
TinyGPT) imports PyTorch, so it is imported explicitly: ``from learnkit.models import TinyGPT``. So is
``learnkit.compat`` (version shims for CPU-only installs, e.g. ``ensure_trl_cpu_support()`` before building a
TRL trainer).
"""

from __future__ import annotations

from learnkit import paths as _paths

_paths.configure_environment()

from learnkit import calculators, checks, colab, data, gcp, llm, meters, plots, stats  # noqa: E402
from learnkit.checks import assert_close, assert_equal, check, expect_failure  # noqa: E402
from learnkit.colab import colab_setup  # noqa: E402
from learnkit.paths import (  # noqa: E402
    ARTIFACTS_DIR,
    CACHE_DIR,
    DOWNLOADS_DIR,
    LEARNING_ROOT,
    artifact_path,
    download_path,
    fast_mode,
)
from learnkit.seed import seed_everything  # noqa: E402

__version__ = "0.1.0"
FAST_MODE: bool = fast_mode()

__all__ = [
    "ARTIFACTS_DIR",
    "CACHE_DIR",
    "DOWNLOADS_DIR",
    "FAST_MODE",
    "LEARNING_ROOT",
    "artifact_path",
    "assert_close",
    "assert_equal",
    "calculators",
    "check",
    "checks",
    "colab",
    "colab_setup",
    "data",
    "download_path",
    "expect_failure",
    "fast_mode",
    "gcp",
    "llm",
    "meters",
    "plots",
    "seed_everything",
    "setup",
    "stats",
]


def setup(seed: int = 42, *, style: bool = True, deterministic: bool = False):
    """Seed everything, apply the plot style and print a one-line environment summary.

    Call it *after* your imports so PyTorch (if imported) is seeded too. Returns a
    ``numpy.random.Generator`` seeded with ``seed``.
    """
    import platform

    rng = seed_everything(seed, deterministic=deterministic)
    if style:
        plots.use_headless_backend_if_needed()
        plots.set_style()
    print(f"learnkit {__version__} · Python {platform.python_version()} · seed={seed} · FAST_MODE={fast_mode()}")
    return rng
